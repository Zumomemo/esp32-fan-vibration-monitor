#include <Arduino.h>
#include <Wire.h>
#include <math.h>

#define SDA_PIN 18
#define SCL_PIN 19
#define MPU_ADDR 0x68
#define SAMPLE_COUNT 50
#define WARNING_THRESHOLD 1.5
#define CRITICAL_THRESHOLD 3.0

bool writeReg(uint8_t reg, uint8_t val) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(reg);
  Wire.write(val);
  return (Wire.endTransmission() == 0);
}

bool readAccelRaw(int16_t &ax, int16_t &ay, int16_t &az) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);  // ACCEL_XOUT_H
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(MPU_ADDR, 6, true) != 6) return false;

  ax = (Wire.read() << 8) | Wire.read();
  ay = (Wire.read() << 8) | Wire.read();
  az = (Wire.read() << 8) | Wire.read();
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(100000);

  // ปลุก MPU-6050 ออกจากโหมด Sleep
  if (!writeReg(0x6B, 0x00)) {
    Serial.println("ERROR: เขียน register 0x6B ไม่สำเร็จ");
    while (true) delay(1000);
  }

  // ตั้งช่วงความเร่ง +-8g (4096 LSB/g)
  writeReg(0x1C, 0x10);
  Serial.println("READY: MPU-6050 (Direct Wire) พร้อมวัดค่า");
}

void loop() {
  double sumSquares = 0.0;
  int validSamples = 0;

  for (int i = 0; i < SAMPLE_COUNT; i++) {
    int16_t ax, ay, az;
    if (readAccelRaw(ax, ay, az)) {
      float gX = ax / 4096.0f;
      float gY = ay / 4096.0f;
      float gZ = az / 4096.0f;

      float totalAccel = sqrt(gX * gX + gY * gY + gZ * gZ) * 9.81f;
      float dynamicAccel = totalAccel - 9.81f;
      sumSquares += (dynamicAccel * dynamicAccel);
      validSamples++;
    }
    delay(10);
  }

  if (validSamples == 0) {
    Serial.println("ERROR: อ่านข้อมูลความเร่งไม่ได้");
    return;
  }

  float rmsVibration = sqrt(sumSquares / validSamples);

  String status = "NORMAL";
  if (rmsVibration >= CRITICAL_THRESHOLD) {
    status = "CRITICAL";
  } else if (rmsVibration >= WARNING_THRESHOLD) {
    status = "WARNING";
  }

  Serial.print("RMS:");
  Serial.print(rmsVibration, 3);
  Serial.print(",STATUS:");
  Serial.println(status);
}