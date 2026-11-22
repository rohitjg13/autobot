/***************************************************************
   Motor driver function definitions - by James Nugen
   *************************************************************/

#ifdef L298_MOTOR_DRIVER
  #define RIGHT_MOTOR_BACKWARD 5
  #define LEFT_MOTOR_BACKWARD  6
  #define RIGHT_MOTOR_FORWARD  9
  #define LEFT_MOTOR_FORWARD   10
  #define RIGHT_MOTOR_ENABLE 12
  #define LEFT_MOTOR_ENABLE 13
#endif

#ifdef L298_ENABLE_PWM
  /* Autobot wiring (see PINMAP.md). Speed = PWM on the enable pin,
     direction = IN pair. Each channel drives the front + rear motor of one side. */
  #define LEFT_MOTOR_ENABLE   10   // PWM
  #define LEFT_MOTOR_IN1      11   // HIGH (with IN2 LOW) = forward
  #define LEFT_MOTOR_IN2      12
  #define RIGHT_MOTOR_ENABLE   5   // PWM
  #define RIGHT_MOTOR_IN1      6   // HIGH (with IN2 LOW) = forward
  #define RIGHT_MOTOR_IN2      7
#endif

void initMotorController();
void setMotorSpeed(int i, int spd);
void setMotorSpeeds(int leftSpeed, int rightSpeed);
void brakeMotors();   // full stop: short the motors instead of coasting
