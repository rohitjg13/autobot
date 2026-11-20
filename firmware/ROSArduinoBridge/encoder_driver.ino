/* *************************************************************
   Encoder definitions
   
   Add an "#ifdef" block to this file to include support for
   a particular encoder board or library. Then add the appropriate
   #define near the top of the main ROSArduinoBridge.ino file.
   
   ************************************************************ */
   
#ifdef USE_BASE

#ifdef ROBOGAIA
  /* The Robogaia Mega Encoder shield */
  #include "MegaEncoderCounter.h"

  /* Create the encoder shield object */
  MegaEncoderCounter encoders = MegaEncoderCounter(4); // Initializes the Mega Encoder Counter in the 4X Count mode
  
  /* Wrap the encoder reading function */
  long readEncoder(int i) {
    if (i == LEFT) return encoders.YAxisGetCount();
    else return encoders.XAxisGetCount();
  }

  /* Wrap the encoder reset function */
  void resetEncoder(int i) {
    if (i == LEFT) return encoders.YAxisReset();
    else return encoders.XAxisReset();
  }
#elif defined(ARDUINO_ENC_COUNTER)
  volatile long left_enc_pos = 0L;
  volatile long right_enc_pos = 0L;
  static const int8_t ENC_STATES [] = {0,1,-1,0,-1,0,0,1,1,0,0,-1,0,-1,1,0};  //encoder lookup table
    
  /* Interrupt routine for LEFT encoder, taking care of actual counting */
  ISR (PCINT2_vect){
  	static uint8_t enc_last=0;
        
	enc_last <<=2; //shift previous state two places
	enc_last |= (PIND & (3 << 2)) >> 2; //read the current state into lowest 2 bits
  
  	left_enc_pos += ENC_STATES[(enc_last & 0x0f)];
  }
  
  /* Interrupt routine for RIGHT encoder, taking care of actual counting */
  ISR (PCINT1_vect){
        static uint8_t enc_last=0;
          	
	enc_last <<=2; //shift previous state two places
	enc_last |= (PINC & (3 << 4)) >> 4; //read the current state into lowest 2 bits
  
  	right_enc_pos += ENC_STATES[(enc_last & 0x0f)];
  }
  
  /* Wrap the encoder reading function */
  long readEncoder(int i) {
    if (i == LEFT) return left_enc_pos;
    else return right_enc_pos;
  }

  /* Wrap the encoder reset function */
  void resetEncoder(int i) {
    if (i == LEFT){
      left_enc_pos=0L;
      return;
    } else { 
      right_enc_pos=0L;
      return;
    }
  }
#elif defined(SINGLE_CHANNEL_ENC)
  /* Single-channel encoders can't sense direction, so each edge is counted in the
     direction the motor driver last commanded for that side.
     ponytail: wrong while a wheel is pushed against its commanded direction (e.g. external
     push at standstill); add quadrature encoders if that matters. */
  volatile long wheel_pos[4] = {0, 0, 0, 0};          // FL, FR, RL, RR (both edges counted)
  volatile int8_t left_dir = 1, right_dir = 1;
  volatile uint8_t last_pind = 0, last_pinb = 0;

  void initEncoders() {
    const uint8_t dmask = _BV(ENC_RR_BIT) | _BV(ENC_FR_BIT) | _BV(ENC_RL_BIT);
    DDRD &= ~dmask;  PORTD |= dmask;                   // inputs + pull-ups (no phantom counts if encoders unpowered)
    DDRB &= ~_BV(ENC_FL_BIT);  PORTB |= _BV(ENC_FL_BIT);
    last_pind = PIND;  last_pinb = PINB;
    PCMSK2 |= dmask;               PCMSK0 |= _BV(ENC_FL_BIT);
    PCICR  |= _BV(PCIE2) | _BV(PCIE0);
  }

  void setEncoderDirection(int i, int8_t dir) {
    if (i == LEFT) left_dir = dir; else right_dir = dir;
  }

  ISR(PCINT2_vect) {               // D2 (RR), D3 (FR), D4 (RL)
    uint8_t now = PIND, changed = now ^ last_pind;
    last_pind = now;
    if (changed & _BV(ENC_FR_BIT)) wheel_pos[1] += right_dir;
    if (changed & _BV(ENC_RL_BIT)) wheel_pos[2] += left_dir;
    if (changed & _BV(ENC_RR_BIT)) wheel_pos[3] += right_dir;
  }

  ISR(PCINT0_vect) {               // D13 (FL)
    uint8_t now = PINB, changed = now ^ last_pinb;
    last_pinb = now;
    if (changed & _BV(ENC_FL_BIT)) wheel_pos[0] += left_dir;
  }

  long readWheelEncoder(uint8_t w) {
    noInterrupts(); long v = wheel_pos[w]; interrupts();   // 32-bit read must be atomic on AVR
    return v;
  }

  long readEncoder(int i) {
    if (i == LEFT) return (readWheelEncoder(0) + readWheelEncoder(2)) / 2;
  #if RR_ENCODER_FITTED
    return (readWheelEncoder(1) + readWheelEncoder(3)) / 2;
  #else
    return readWheelEncoder(1);
  #endif
  }

  void resetEncoder(int i) {
    noInterrupts();
    if (i == LEFT) { wheel_pos[0] = 0; wheel_pos[2] = 0; }
    else           { wheel_pos[1] = 0; wheel_pos[3] = 0; }
    interrupts();
  }
#else
  #error A encoder driver must be selected!
#endif

/* Wrap the encoder reset function */
void resetEncoders() {
  resetEncoder(LEFT);
  resetEncoder(RIGHT);
}

#endif

