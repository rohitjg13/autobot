/* *************************************************************
   Encoder driver function definitions - by James Nugen
   ************************************************************ */
   
   
#ifdef ARDUINO_ENC_COUNTER
  //below can be changed, but should be PORTD pins; 
  //otherwise additional changes in the code are required
  #define LEFT_ENC_PIN_A PD2  //pin 2
  #define LEFT_ENC_PIN_B PD3  //pin 3
  
  //below can be changed, but should be PORTC pins
  #define RIGHT_ENC_PIN_A PC4  //pin A4
  #define RIGHT_ENC_PIN_B PC5   //pin A5
#endif

#ifdef SINGLE_CHANNEL_ENC
  /* Autobot: one single-channel optical encoder per wheel (see PINMAP.md).
     D2-D4 are on PORTD (PCINT2), D13 is PB5 (PCINT0). */
  #define ENC_RR_BIT  PD2   // D2  rear-right  (disc missing for now)
  #define ENC_FR_BIT  PD3   // D3  front-right
  #define ENC_RL_BIT  PD4   // D4  rear-left
  #define ENC_FL_BIT  PB5   // D13 front-left
  /* Set to 1 once the rear-right disc is fitted: right side then averages FR + RR. */
  #define RR_ENCODER_FITTED 0   // 2026-11-22: RR over-counts on the floor (slips), robot curved right; right side = FR only. E still reports RR.
  void initEncoders();
  void setEncoderDirection(int i, int8_t dir);
  long readWheelEncoder(uint8_t w);   // 0=FL 1=FR 2=RL 3=RR, raw signed edge counts
#endif

long readEncoder(int i);
void resetEncoder(int i);
void resetEncoders();

