/*
  BetaBots V4 controller firmware - Arduino Mega 2560 + RAMPS 1.4
  Talks to the Raspberry Pi over USB serial (115200). Protocol: see vision/README.md.

  Motors (RAMPS socket -> joint):
    X  -> base (NEMA23)        Y  -> shoulder (NEMA24)     Z -> elbow (NEMA24)
    E0 -> wrist pitch (NEMA17) E1 -> wrist roll (NEMA17)
  The NEMA23/24 motors pull far more current than A4988/DRV8825 sticks can give.
  Use external drivers (TB6600, DM542, ...) wired to the same STEP/DIR/EN pins.

  Gripper: choose ONE below.
    GRIPPER_HOBBY_SERVO  - PWM servo on RAMPS SER1 header (D11)
    GRIPPER_HERKULEX     - HerkuleX DRS-0101 (in the V4 BOM) on Serial1
                           (TX1=D18, RX1=D19 = RAMPS Z-MIN/Z-MAX endstop pins)
  Needs library: AccelStepper (Library Manager).
  Status: compiles against stubs; NOT yet run on real hardware.
*/
#include <AccelStepper.h>

#define GRIPPER_HOBBY_SERVO
// #define GRIPPER_HERKULEX

#ifdef GRIPPER_HOBBY_SERVO
#include <Servo.h>
Servo gripServo;
const int SERVO_PIN = 11;
const int SERVO_CLOSED_US = 1000;   // tune to your gripper
const int SERVO_OPEN_US = 2000;
#endif

#ifdef GRIPPER_HERKULEX
const uint8_t HKX_ID = 0xFD;        // factory default ID; change if you re-IDed it
const int HKX_CLOSED = 300;         // 21..1002 position units; tune to your gripper
const int HKX_OPEN = 700;
#endif

const int N = 5;
//                         X   Y   Z  E0  E1
const int STEP_PIN[N] = { 54, 60, 46, 26, 36 };
const int DIR_PIN[N]  = { 55, 61, 48, 28, 34 };
const int EN_PIN[N]   = { 38, 56, 62, 24, 30 };

// Max speed / accel per motor in steps/s and steps/s^2 at speed=100.
// Start LOW and raise after testing. These depend on microstepping + gearing.
const float MAX_SPEED[N] = { 4000, 3000, 3000, 4000, 4000 };
const float MAX_ACCEL[N] = { 3000, 2000, 2000, 3000, 3000 };

AccelStepper m[N] = {
  AccelStepper(AccelStepper::DRIVER, STEP_PIN[0], DIR_PIN[0]),
  AccelStepper(AccelStepper::DRIVER, STEP_PIN[1], DIR_PIN[1]),
  AccelStepper(AccelStepper::DRIVER, STEP_PIN[2], DIR_PIN[2]),
  AccelStepper(AccelStepper::DRIVER, STEP_PIN[3], DIR_PIN[3]),
  AccelStepper(AccelStepper::DRIVER, STEP_PIN[4], DIR_PIN[4]),
};

int gripPct = 100;
char buf[96];
uint8_t blen = 0;

void enableAll(bool on) {
  for (int i = 0; i < N; i++) digitalWrite(EN_PIN[i], on ? LOW : HIGH);  // EN is active LOW
}

#ifdef GRIPPER_HERKULEX
// Packet: FF FF size id cmd chk1 chk2 data...
void hkxSend(uint8_t cmd, const uint8_t* data, uint8_t len) {
  uint8_t size = 7 + len;
  uint8_t c1 = size ^ HKX_ID ^ cmd;
  for (uint8_t i = 0; i < len; i++) c1 ^= data[i];
  c1 &= 0xFE;
  uint8_t c2 = (~c1) & 0xFE;
  uint8_t hdr[7] = { 0xFF, 0xFF, size, HKX_ID, cmd, c1, c2 };
  Serial1.write(hdr, 7);
  Serial1.write(data, len);
}
void hkxTorqueOn() {
  uint8_t d[3] = { 52, 1, 0x60 };            // RAM_WRITE addr 52 (torque control) = 0x60 on
  hkxSend(0x03, d, 3);
}
void hkxClear() {
  uint8_t d[4] = { 48, 2, 0, 0 };            // clear status error registers
  hkxSend(0x03, d, 4);
}
void hkxGoto(int pos) {
  uint8_t d[5] = { 60, (uint8_t)(pos & 0xFF), (uint8_t)(pos >> 8), 0x04, HKX_ID };  // S_JOG, ~670 ms, green LED
  hkxSend(0x06, d, 5);
}
#endif

void setGripper(int pct) {
  gripPct = constrain(pct, 0, 100);
#ifdef GRIPPER_HOBBY_SERVO
  gripServo.writeMicroseconds(map(gripPct, 0, 100, SERVO_CLOSED_US, SERVO_OPEN_US));
#endif
#ifdef GRIPPER_HERKULEX
  hkxGoto(map(gripPct, 0, 100, HKX_CLOSED, HKX_OPEN));
#endif
}

bool moving() {
  for (int i = 0; i < N; i++)
    if (m[i].distanceToGo() != 0) return true;
  return false;
}

// Scale each motor's speed/accel so all joints arrive at roughly the same time.
void startMove(long target[N], int speedPct) {
  float f = constrain(speedPct, 1, 100) / 100.0;
  float tmax = 0, t[N];
  for (int i = 0; i < N; i++) {
    long d = labs(target[i] - m[i].currentPosition());
    t[i] = d / (MAX_SPEED[i] * f);
    if (t[i] > tmax) tmax = t[i];
  }
  for (int i = 0; i < N; i++) {
    float k = (tmax > 0 && t[i] > 0) ? t[i] / tmax : 1.0;
    m[i].setMaxSpeed(max(1.0f, MAX_SPEED[i] * f * k));
    m[i].setAcceleration(max(1.0f, MAX_ACCEL[i] * f * k));
    m[i].moveTo(target[i]);
  }
}

void handle(char* line) {
  char* tok = strtok(line, " ");
  if (!tok) return;
  char c = tok[0];
  if (c == 'M') {
    long tgt[N];
    for (int i = 0; i < N; i++) {
      char* s = strtok(NULL, " ");
      if (!s) { Serial.println(F("err M needs 5 targets + speed")); return; }
      tgt[i] = atol(s);
    }
    char* s = strtok(NULL, " ");
    if (!s) { Serial.println(F("err missing speed")); return; }
    startMove(tgt, atoi(s));
    Serial.println(F("ok"));
  } else if (c == 'G') {
    char* s = strtok(NULL, " ");
    if (!s) { Serial.println(F("err G needs 0-100")); return; }
    setGripper(atoi(s));
    Serial.println(F("ok"));
  } else if (c == '?') {
    Serial.print(moving() ? F("MOVING") : F("IDLE"));
    for (int i = 0; i < N; i++) { Serial.print(' '); Serial.print(m[i].currentPosition()); }
    Serial.print(' '); Serial.println(gripPct);
  } else if (c == 'Z') {
    for (int i = 0; i < N; i++) { m[i].setCurrentPosition(0); }
    Serial.println(F("ok"));
  } else if (c == 'E') {
    char* s = strtok(NULL, " ");
    enableAll(s && atoi(s));
    Serial.println(F("ok"));
  } else if (c == 'S') {
    for (int i = 0; i < N; i++) m[i].stop();
    Serial.println(F("ok"));
  } else {
    Serial.println(F("err unknown command"));
  }
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < N; i++) {
    pinMode(EN_PIN[i], OUTPUT);
    m[i].setMaxSpeed(MAX_SPEED[i] * 0.3);
    m[i].setAcceleration(MAX_ACCEL[i] * 0.3);
  }
  enableAll(true);
#ifdef GRIPPER_HOBBY_SERVO
  gripServo.attach(SERVO_PIN);
#endif
#ifdef GRIPPER_HERKULEX
  Serial1.begin(115200);
  delay(100);
  hkxClear();
  hkxTorqueOn();
#endif
  setGripper(100);
  Serial.println(F("# betabots_controller ready"));
}

void loop() {
  for (int i = 0; i < N; i++) m[i].run();
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      if (blen) { buf[blen] = 0; handle(buf); blen = 0; }
    } else if (blen < sizeof(buf) - 1) {
      buf[blen++] = ch;
    }
  }
}
