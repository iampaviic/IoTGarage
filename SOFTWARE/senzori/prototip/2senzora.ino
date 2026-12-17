#include <WiFi.h>
#include <HTTPClient.h>

const int trigPins[2] = {0, 4};
const int echoPins[2] = {1, 5};

const char* ssid = "WIFI_SSID";            // upisati lokalno, ne komitati
const char* password = "WIFI_PASSWORD";    // upisati lokalno, ne komitati

const char* serverIP = "THINGSBOARD_IP";   // IP ThingsBoard posluzitelja
const int serverPort = 8080;
const char* token = "DEVICE_ACCESS_TOKEN";  // access token uredjaja u ThingsBoardu, ne komitati

const int trigPin = 0;
const int echoPin = 1;
const int greenPin = 4;
const int redPin = 5;

#define SOUND_SPEED 0.034

long duration[2];
float distance[2];
uint8_t oldStates = 0;
uint8_t newStates = 0;

void setup() {
  Serial.begin(115200); // Starts the serial communication, kasnije brisat
  //setup
  for (int i = 0; i < 2; i++){
    pinMode(trigPins[i], OUTPUT);
    pinMode(echoPins[i], INPUT);
  }

  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  
  Serial.println("\nConnected to WiFi!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());
}

void loop() {

  for (int i = 0; i < 2; i++){
    int trigPin = trigPins[i];
    int echoPin = echoPins[i];

    // Clears the trigPin
    digitalWrite(trigPin, LOW);
    delayMicroseconds(2);
    // Sets the trigPin on HIGH state for 10 micro seconds
    digitalWrite(trigPin, HIGH);
    delayMicroseconds(10);
    digitalWrite(trigPin, LOW);
    
    // Reads the echoPin, returns the sound wave travel time in microseconds
    duration[i] = pulseIn(echoPin, HIGH);
    
    // Calculate the distance
    distance[i] = duration[i] * SOUND_SPEED/2;

    if (distance[i] < 5){
      //ispod thresholda, mjeso zauzeto
      newStates |= (1 << i);
      Serial.print("mjesto ");
      Serial.print(i);
      Serial.print(": zauzeto ");
      Serial.println(distance[i]);
    }
    else {
      newStates &= ~(1 << i);
      Serial.print("mjesto ");
      Serial.print(i);
      Serial.print(": otvoreno ");
      Serial.println(distance[i]);
    }

    delay(500);
  }

  if (oldStates != newStates) {
    sendHttp();
  }

  oldStates = newStates;
}

void sendHttp() {
  HTTPClient http;

  String url = "http://" + String(serverIP) + ":" + String(serverPort) + "/api/v1/" + String(token) + "/telemetry";

  http.begin(url);
  http.addHeader("Content-Type", "application/json");

  // Build JSON payload dynamically with the distance variable
  // String payload = "{\"distance\":" + String(distance, 1) + "}";

  String payload = "{\"state\":" + String(newStates) + "}";

  int httpResponseCode = http.POST(payload);

  if (httpResponseCode > 0) {
    Serial.print("HTTP Response code: ");
    Serial.println(httpResponseCode);
  } else {
    Serial.print("Error on sending POST: ");
    Serial.println(httpResponseCode);
  }

  http.end();
}
