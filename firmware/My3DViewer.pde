/*
 * ======================================================================================
 * 项目：DeepDive Pro - 3D 姿态解算终端 (Attitude Solver)
 * 功能：实时解析 Pitch/Roll/Yaw 并驱动 3D 模型
 * 交互：
 * [C] 键 -> 校准零点 (Calibration)
 * [R] 键 -> 复位视图 (Reset)
 * ======================================================================================
 */

import processing.serial.*;

Serial myPort;
PShape myModel; 

// --- 接收数据变量 ---
// 顺序: Pitch, Roll, Yaw, Az, Pressure, State
float pitch = 0, roll = 0, yaw = 0;
float az_g = 0;
float pressure = 0;
int sysState = 0; // 0:IDLE, 1:DRILLING, 2:TRIGGERED

// --- 姿态校准变量 ---
// 因为刚拿起来时角度肯定不是 0，我们需要记录“初始偏移量”
float offsetPitch = 0;
float offsetRoll = 0;
float offsetYaw = 0;

void setup() {
  size(1280, 800, P3D); // 3D 画布
  smooth(8); // 开启8倍抗锯齿，让模型边缘更平滑
  
  // 串口初始化
  printArray(Serial.list());
  try {
    // 【注意】请确认您的端口索引，通常是 [0] 或 [1]
    String portName = Serial.list()[0]; 
    myPort = new Serial(this, portName, 921600); // 必须匹配 ESP32 的高速波特率
    myPort.bufferUntil('\n'); 
  } catch (Exception e) {
    println("Error: 串口连接失败，请检查端口号或USB连接。");
  }
  
  // 加载模型
  try {
    myModel = loadShape("model1.obj"); 
    
    if (myModel != null) {
      // 归一化模型大小 (防止模型太小或太大看不见)
      // 如果您的模型加载后很奇怪，可以注释掉下面这行手动 scale
      myModel.scale(150); 
      myModel.disableStyle(); // 禁用自带材质，以便我们用代码上色
    }
  } catch (Exception e) {
    println("Error: 找不到 model.obj，请确保它在 data 文件夹内。");
  }
}

void draw() {
  // 1. 背景处理
  updateBackground();
  
  // 2. 绘制 2D 数据面板
  // (注意：drawHUD 里面有 noLights()，它会把灯关掉)
  drawHUD();

  // --- 3. 3D 姿态变换核心 ---
  pushMatrix();
    // 移到屏幕中心
    translate(width/2, height/2, 0); 
    
    // 【关键修复在这里】
    // 必须在 drawHUD() 之后、画模型之前开灯！
    // 这样才能确保灯光作用在模型上，而不是被 HUD 关掉。
    lights(); 
    // 如果觉得阴影太黑，可以额外补一点点环境光（可选）
    // ambientLight(50, 50, 50);

   // 1. 关闭 X 轴 (刚才试过不对)
    rotateX(radians(-(yaw - offsetYaw)));
    
    // 2. 关闭 Z 轴
    rotateZ(radians(-(roll - offsetRoll)));
    
    // 3. 【当前测试】把 Pitch 数据给 Y 轴
    // 请观察：现在上下翘动传感器，模型是跟着动了吗？
    rotateY(radians(-(pitch - offsetPitch)));
    // 模型自身的修正旋转
    rotateX(PI/2); 
    rotateY(PI);
    rotateZ(PI/2);
    
    // 绘制模型
    drawModel();
    
  popMatrix();
}

void drawModel() {
  float scaleFactor = 2.0; 
  scale(scaleFactor); 
  noStroke(); // 关掉轮廓线，追求真实感
  
  // --- 3. 材质核心设置 (从测试代码搬回来的) ---
  // 这两行决定了模型会不会反光，是否有金属/塑料质感
  specular(255, 255, 255); // 白色高光
  shininess(15.0);         // 光泽度 (数值越大高光越集中)
  
  // --- 4. 颜色与状态逻辑 (优化版) ---
  // 【重要】默认关闭自发光，否则阴影会被吃掉
  emissive(0); 

  if (sysState == 2) {
    // [报警状态] 红色闪烁
    if (frameCount % 10 < 5) fill(255, 0, 0); 
    else fill(150, 0, 0);
  } 
  else if (sysState == 1) {
    // [钻削状态] 压力变色 (绿 -> 黄)
    float pColor = map(pressure, 0, 4095, 0, 255);
    fill(pColor, 255, 0); 
  } 
  else {
    // [待机状态] 科技蓝 + 呼吸效果
    // 之前的呼吸灯用了 emissive() 导致模型扁平
    // 现在我们改为调整 fill() 的亮度，既保留呼吸感，又保留立体阴影
    float bright = 180 + 75 * sin(frameCount * 0.05); 
    fill(0, bright * 0.8, 255); 
  }
  
  // 绘制
  if (myModel != null) {
    shape(myModel);
  } else {
    box(50, 200, 50);
  }
}

// 绘制 2D 数据面板
void drawHUD() {
  pushMatrix(); // 隔离 3D 变换
  hint(DISABLE_DEPTH_TEST); // 确保文字永远在最上层
  camera(); // 重置相机为默认 2D 视图
  noLights();
  
  // 左上角数据区
  fill(0, 150); noStroke();
  rect(10, 10, 250, 180, 10);
  
  fill(255); textSize(14); textAlign(LEFT);
  text("SYSTEM STATE: " + getStateName(sysState), 30, 40);
  
  fill(200);
  text("Pressure: " + int(pressure), 30, 70);
  text("Accel Z: " + nfp(az_g, 1, 2) + " g", 30, 90);
  
  stroke(255); line(30, 105, 200, 105);
  
  fill(0, 255, 255);
  text("Pitch: " + nfp(pitch - offsetPitch, 3, 1) + "°", 30, 130);
  fill(255, 0, 255);
  text("Roll : " + nfp(roll - offsetRoll, 3, 1) + "°", 30, 150);
  fill(255, 255, 0);
  text("Yaw  : " + nfp(yaw - offsetYaw, 3, 1) + "°", 30, 170);
  
  // 底部提示
  textAlign(CENTER); fill(150);
  text("[Press 'C' to Calibrate Orientation]", width/2, height - 30);
  
  hint(ENABLE_DEPTH_TEST);
  popMatrix();
}

void updateBackground() {
  if (sysState == 2) {
    background(100, 0, 0); // 报警：深红背景
  } else if (sysState == 1) {
    background(50); // 钻削：深灰
  } else {
    background(20); // 待机：黑灰
  }
}

String getStateName(int s) {
  if (s == 0) return "IDLE";
  if (s == 1) return "DRILLING";
  if (s == 2) return "BREAKTHROUGH!";
  return "UNKNOWN";
}

// 键盘交互
void keyPressed() {
  if (key == 'c' || key == 'C') {
    // 校准：将当前角度设为偏移量
    offsetPitch = pitch;
    offsetRoll = roll;
    offsetYaw = yaw;
    println("Calibration Done! Zero point set.");
  }
  if (key == 'r' || key == 'R') {
    // 复位
    offsetPitch = 0;
    offsetRoll = 0;
    offsetYaw = 0;
  }
}

void serialEvent(Serial p) {
  try {
    String s = p.readString();
    if (s != null) {
      s = trim(s);
      float[] vals = float(split(s, ','));
      
      // 现在我们发的是 9 个数据
      if (vals.length >= 9) {
        // 前面 0-5 是原始数据(Ax...Gz)，Processing 暂时不用，跳过
        
        // 我们只需要后面这些：
        pitch    = vals[6]; // 第7个数据是 Pitch
        // roll  = vals[?]; // 如果你需要 Roll，记得在 ESP32 也发出来，目前代码只发了 Pitch
        // yaw   = vals[?]; // 同上
        
        // 注意：上面的 ESP32 代码为了省流，只发了 Pitch 用于穿透检测参考。
        // 如果你想在 Processing 里看全姿态，ESP32 里的 Serial.print 也要把 Roll 和 Yaw 加上。
        // 但对于穿透检测，Pitch 足够了。
        
        az_g     = vals[7]; // 第8个数据是 LinZ
        sysState = int(vals[8]); // 第9个数据是 State
      }
    }
  } catch (Exception e) { }
}
