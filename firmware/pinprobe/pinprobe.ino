// Pin probe for D2..D13. Boots with every pin INPUT (same as reset state: nothing driven).
// Serial 115200 commands (one per line):
//   M<ms>            monitor: every <ms> print "M lv=<levels> e=<edges per pin D2..D13>"
//   T<ms> p,p,p...   drive test: listed pins -> OUTPUT LOW; then each listed pin HIGH for <ms>,
//                    counting edges on every NON-listed pin; prints "T <pin> e=<edges D2..D13>"
//   U<ms> p,p,...   same, but listed pins idle HIGH and each is pulsed LOW
//   W<pin> <0|1>     drive one pin as output
//   C<ms>            count edges for <ms>, then all driven pins LOW (motors never left running)
//   X                stop: listed/driven pins LOW, monitor off
const uint8_t FIRST = 2, LAST = 13, N = LAST - FIRST + 1;
bool driven[N];
uint16_t edges[N];
uint8_t last[N];
long monMs = 0; unsigned long monT = 0;

void sample() {
  for (uint8_t i = 0; i < N; i++) {
    if (driven[i]) continue;
    uint8_t v = digitalRead(FIRST + i);
    if (v != last[i]) { edges[i]++; last[i] = v; }
  }
}
void clearEdges() { for (uint8_t i = 0; i < N; i++) { edges[i] = 0; if (!driven[i]) last[i] = digitalRead(FIRST + i); } }
void printEdges() { Serial.print(F(" e=")); for (uint8_t i = 0; i < N; i++) { Serial.print(edges[i]); Serial.print(i < N - 1 ? ',' : '\n'); } }
void allStop() { for (uint8_t i = 0; i < N; i++) if (driven[i]) digitalWrite(FIRST + i, LOW); }

void setup() {
  for (uint8_t i = 0; i < N; i++) { pinMode(FIRST + i, INPUT); driven[i] = false; }
  Serial.begin(115200);
  clearEdges();
  Serial.println(F("READY pinprobe"));
}

void loop() {
  sample();
  if (monMs && millis() - monT >= (unsigned long)monMs) {
    monT = millis();
    Serial.print(F("M lv="));
    for (uint8_t i = 0; i < N; i++) Serial.print(driven[i] ? 'D' : (char)('0' + last[i]));
    printEdges(); clearEdges();
  }
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim();
  if (c[0] == 'M') { monMs = c.substring(1).toInt(); monT = millis(); clearEdges(); }
  else if (c[0] == 'W') {        // W<pin> <0|1>: drive pin as output
    int sp = c.indexOf(' '); int pin = c.substring(1, sp).toInt(); int v = c.substring(sp + 1).toInt();
    if (pin < FIRST || pin > LAST) { Serial.println(F("ERR pin")); return; }
    driven[pin - FIRST] = true; digitalWrite(pin, v ? HIGH : LOW); pinMode(pin, OUTPUT); Serial.println(F("OK"));
  }
  else if (c[0] == 'C') {        // C<ms>: count edges on undriven pins, then drive every driven pin LOW (safety)
    long ms = c.substring(1).toInt(); if (ms <= 0 || ms > 3000) { Serial.println(F("ERR ms")); return; }
    clearEdges(); unsigned long t0 = millis(); while (millis() - t0 < (unsigned long)ms) sample();
    allStop(); Serial.print(F("C")); printEdges();
  }
  else if (c[0] == 'X') { allStop(); monMs = 0; Serial.println(F("STOPPED")); }
  else if (c[0] == 'T' || c[0] == 'U') {
    bool inv = c[0] == 'U';   // U: idle HIGH, pulse LOW (active-low drivers / enable lines)
    monMs = 0;
    int sp = c.indexOf(' '); long ms = c.substring(1, sp).toInt();
    if (ms <= 0 || ms > 3000) { Serial.println(F("ERR ms")); return; }   // cap: never drive >3 s
    uint8_t list[N]; uint8_t k = 0; String rest = c.substring(sp + 1);
    while (rest.length() && k < N) {
      int cm = rest.indexOf(','); int p = (cm < 0 ? rest : rest.substring(0, cm)).toInt();
      if (p >= FIRST && p <= LAST) list[k++] = p;
      rest = cm < 0 ? "" : rest.substring(cm + 1);
    }
    for (uint8_t j = 0; j < k; j++) { driven[list[j] - FIRST] = true; digitalWrite(list[j], inv ? HIGH : LOW); pinMode(list[j], OUTPUT); }
    delay(300);
    for (uint8_t j = 0; j < k; j++) {
      clearEdges();
      digitalWrite(list[j], inv ? LOW : HIGH);
      unsigned long t0 = millis(); while (millis() - t0 < (unsigned long)ms) sample();
      digitalWrite(list[j], inv ? HIGH : LOW);
      Serial.print(inv ? F("U ") : F("T ")); Serial.print(list[j]); printEdges();
      unsigned long t1 = millis(); while (millis() - t1 < 700) sample();   // let wheel stop
    }
    for (uint8_t j = 0; j < k; j++) digitalWrite(list[j], LOW);   // end with everything LOW
    Serial.println(F("TDONE"));
  }
}
