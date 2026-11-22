/***************************************************************
   Motor driver definitions
   
   Add a "#elif defined" block to this file to include support
   for a particular motor driver.  Then add the appropriate
   #define near the top of the main ROSArduinoBridge.ino file.
   
   *************************************************************/

#ifdef USE_BASE
   
#ifdef POLOLU_VNH5019
  /* Include the Pololu library */
  #include "DualVNH5019MotorShield.h"

  /* Create the motor driver object */
  DualVNH5019MotorShield drive;
  
  /* Wrap the motor driver initialization */
  void initMotorController() {
    drive.init();
  }

  /* Wrap the drive motor set speed function */
  void setMotorSpeed(int i, int spd) {
    if (i == LEFT) drive.setM1Speed(spd);
    else drive.setM2Speed(spd);
  }

  // A convenience function for setting both motor speeds
  void setMotorSpeeds(int leftSpeed, int rightSpeed) {
    setMotorSpeed(LEFT, leftSpeed);
    setMotorSpeed(RIGHT, rightSpeed);
  }
#elif defined POLOLU_MC33926
  /* Include the Pololu library */
  #include "DualMC33926MotorShield.h"

  /* Create the motor driver object */
  DualMC33926MotorShield drive;
  
  /* Wrap the motor driver initialization */
  void initMotorController() {
    drive.init();
  }

  /* Wrap the drive motor set speed function */
  void setMotorSpeed(int i, int spd) {
    if (i == LEFT) drive.setM1Speed(spd);
    else drive.setM2Speed(spd);
  }

  // A convenience function for setting both motor speeds
  void setMotorSpeeds(int leftSpeed, int rightSpeed) {
    setMotorSpeed(LEFT, leftSpeed);
    setMotorSpeed(RIGHT, rightSpeed);
  }
#elif defined L298_MOTOR_DRIVER
  void initMotorController() {
    digitalWrite(RIGHT_MOTOR_ENABLE, HIGH);
    digitalWrite(LEFT_MOTOR_ENABLE, HIGH);
  }
  
  void setMotorSpeed(int i, int spd) {
    unsigned char reverse = 0;
  
    if (spd < 0)
    {
      spd = -spd;
      reverse = 1;
    }
    if (spd > 255)
      spd = 255;
    
    if (i == LEFT) { 
      if      (reverse == 0) { analogWrite(LEFT_MOTOR_FORWARD, spd); analogWrite(LEFT_MOTOR_BACKWARD, 0); }
      else if (reverse == 1) { analogWrite(LEFT_MOTOR_BACKWARD, spd); analogWrite(LEFT_MOTOR_FORWARD, 0); }
    }
    else /*if (i == RIGHT) //no need for condition*/ {
      if      (reverse == 0) { analogWrite(RIGHT_MOTOR_FORWARD, spd); analogWrite(RIGHT_MOTOR_BACKWARD, 0); }
      else if (reverse == 1) { analogWrite(RIGHT_MOTOR_BACKWARD, spd); analogWrite(RIGHT_MOTOR_FORWARD, 0); }
    }
  }
  
  void setMotorSpeeds(int leftSpeed, int rightSpeed) {
    setMotorSpeed(LEFT, leftSpeed);
    setMotorSpeed(RIGHT, rightSpeed);
  }
#elif defined L298_ENABLE_PWM
  void initMotorController() {
    const uint8_t pins[] = {LEFT_MOTOR_ENABLE, LEFT_MOTOR_IN1, LEFT_MOTOR_IN2,
                            RIGHT_MOTOR_ENABLE, RIGHT_MOTOR_IN1, RIGHT_MOTOR_IN2};
    for (uint8_t p : pins) { digitalWrite(p, LOW); pinMode(p, OUTPUT); }   // enables LOW = motors off
  }

  void setMotorSpeed(int i, int spd) {
    if (spd > MAX_PWM) spd = MAX_PWM;
    if (spd < -MAX_PWM) spd = -MAX_PWM;
    uint8_t en  = (i == LEFT) ? LEFT_MOTOR_ENABLE : RIGHT_MOTOR_ENABLE;
    uint8_t in1 = (i == LEFT) ? LEFT_MOTOR_IN1 : RIGHT_MOTOR_IN1;
    uint8_t in2 = (i == LEFT) ? LEFT_MOTOR_IN2 : RIGHT_MOTOR_IN2;
    if (spd == 0) { analogWrite(en, 0); return; }        // coast; keep last direction for coasting counts
    setEncoderDirection(i, spd > 0 ? 1 : -1);
    digitalWrite(in1, spd > 0 ? HIGH : LOW);
    digitalWrite(in2, spd > 0 ? LOW : HIGH);
    analogWrite(en, abs(spd));
  }

  void setMotorSpeeds(int leftSpeed, int rightSpeed) {
    setMotorSpeed(LEFT, leftSpeed);
    setMotorSpeed(RIGHT, rightSpeed);
  }

  /* Autobot: coasting stops were uneven (one side rolled on and swung the robot ~10 deg).
     L298 brake = enable on, IN1 = IN2 = LOW: each motor is shorted and stops in a few cm.
     Draws nothing from the battery. Next setMotorSpeed() sets the direction pins again. */
  void brakeMotors() {
    const uint8_t ins[] = {LEFT_MOTOR_IN1, LEFT_MOTOR_IN2, RIGHT_MOTOR_IN1, RIGHT_MOTOR_IN2};
    for (uint8_t p : ins) digitalWrite(p, LOW);
    analogWrite(LEFT_MOTOR_ENABLE, MAX_PWM);
    analogWrite(RIGHT_MOTOR_ENABLE, MAX_PWM);
  }
#else
  #error A motor driver must be selected!
#endif

#endif
