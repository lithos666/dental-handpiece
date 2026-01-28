#include <Wire.h>
#include <math.h>
#include <Arduino.h>

// --- 硬件定义 ---
#define PIN_SDA 22
#define PIN_SCL 23
#define MPU_ADDR 0x68

// --- 算法参数 ---
const float filter_alpha = 0.98; // 互补滤波系数
const float lp_alpha = 0.1;      // 线性加速度滤波

// --- 阈值设置 ---
const float THRESHOLD_IDLE = 0.05;
const float THRESHOLD_DRILL = 0.10;
const float THRESHOLD_BREAKTHROUGH = 0.8;

// --- 全局变量 ---
float ax, ay, az; 
float gx, gy, gz; 

// 姿态
float roll = 0, pitch = 0, yaw = 0;
unsigned long last_time = 0;

// 线性加速度
float grav_x = 0, grav_y = 0, grav_z = 0;
float lin_x = 0, lin_y = 0, lin_z = 0;

// 系统状态
int sysState = 0; 
unsigned long breakthrough_timer = 0; 

void initMPU6050();
void readMPU();

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_SDA, PIN_SCL);
  Wire.setClock(400000);

  initMPU6050();
  delay(500);
  readMPU();
  grav_x = ax; grav_y = ay; grav_z = az;
  last_time = millis();
}

void initMPU6050() {
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x6B); Wire.write(0x00); Wire.endTransmission(true);
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x1C); Wire.write(0x18); Wire.endTransmission(true); 
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x1B); Wire.write(0x18); Wire.endTransmission(true); 
}

void readMPU() {
  Wire.beginTransmission(MPU_ADDR); Wire.write(0x3B); Wire.endTransmission(false);
  Wire.requestFrom((int)MPU_ADDR, 14);
  if (Wire.available() == 14) {
    int16_t raw_ax = (Wire.read() << 8) | Wire.read();
    int16_t raw_ay = (Wire.read() << 8) | Wire.read();
    int16_t raw_az = (Wire.read() << 8) | Wire.read();
    Wire.read(); Wire.read(); 
    int16_t raw_gx = (Wire.read() << 8) | Wire.read();
    int16_t raw_gy = (Wire.read() << 8) | Wire.read();
    int16_t raw_gz = (Wire.read() << 8) | Wire.read();
    
    // 转换单位
    ax = (float)raw_ax / 2048.0; 
    ay = (float)raw_ay / 2048.0; 
    az = (float)raw_az / 2048.0;
    gx = (float)raw_gx / 16.4;
    gy = (float)raw_gy / 16.4;
    gz = (float)raw_gz / 16.4;
  }
}

void loop() {
  readMPU(); // 获取原始数据 (Raw Data)
  
  unsigned long current_time = millis();
  float dt = (current_time - last_time) / 1000.0;
  last_time = current_time;

  // --- 算法处理 (Processed Data) ---
  // 1. 姿态解算
  float acc_roll  = atan2(ay, az) * 180.0 / M_PI;
  float acc_pitch = atan2(-ax, sqrt(ay*ay + az*az)) * 180.0 / M_PI;
  roll  = filter_alpha * (roll + gx * dt) + (1.0 - filter_alpha) * acc_roll;
  pitch = filter_alpha * (pitch + gy * dt) + (1.0 - filter_alpha) * acc_pitch;
  yaw   = yaw + gz * dt; 

  // 2. 线性加速度提取
  grav_x = lp_alpha * ax + (1.0 - lp_alpha) * grav_x;
  grav_y = lp_alpha * ay + (1.0 - lp_alpha) * grav_y;
  grav_z = lp_alpha * az + (1.0 - lp_alpha) * grav_z;
  lin_z = az - grav_z;

  // 3. 状态机逻辑
  float vibration_level = abs(lin_z); 
  if (millis() - breakthrough_timer < 1000) {
    sysState = 2; 
  } else {
    if (vibration_level > THRESHOLD_BREAKTHROUGH) {
      sysState = 2;
      breakthrough_timer = millis(); 
    } else if (vibration_level > THRESHOLD_DRILL) {
      sysState = 1;
    } else {
      sysState = 0;
    }
  }

  // === 4. 发送全量数据 (9列) ===
  // 顺序: Ax, Ay, Az, Gx, Gy, Gz (原始6轴) + Pitch, LinZ, State (算法结果)
  
  Serial.print(ax, 3); Serial.print(",");
  Serial.print(ay, 3); Serial.print(",");
  Serial.print(az, 3); Serial.print(",");
  Serial.print(gx, 1); Serial.print(",");
  Serial.print(gy, 1); Serial.print(",");
  Serial.print(gz, 1); Serial.print(",");
  
  // 你的 Python 标注工具和 Processing 仍然需要这些：
  Serial.print(pitch, 2); Serial.print(","); 
  Serial.print(lin_z, 3); Serial.print(",");
  Serial.println(sysState); 

  delay(10); // 100Hz
}