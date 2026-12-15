<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/banner-dark.svg">
  <img alt="Shubham Soni, R&amp;D engineer at Neuroequilibrium, Jaipur. Embedded firmware, PCB design and computer vision." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/banner-light.svg" width="100%">
</picture>

<!-- GitHub hides a link whose address ends in #gh-dark-mode-only or #gh-light-mode-only in the other theme. -->
<a href="https://www.linkedin.com/in/shubham-soni-9817201a3#gh-dark-mode-only"><img alt="LinkedIn" src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/link-linkedin-dark.svg" height="44"></a>
<a href="https://www.linkedin.com/in/shubham-soni-9817201a3#gh-light-mode-only"><img alt="LinkedIn" src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/link-linkedin-light.svg" height="44"></a>
<a href="https://stackoverflow.com/users/21527928#gh-dark-mode-only"><img alt="Stack Overflow" src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/link-stackoverflow-dark.svg" height="44"></a>
<a href="https://stackoverflow.com/users/21527928#gh-light-mode-only"><img alt="Stack Overflow" src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/link-stackoverflow-light.svg" height="44"></a>

I design circuit boards, write the firmware that runs on them and add camera-based vision when a device needs to see. At Neuroequilibrium in Jaipur, I build hardware and firmware for medical diagnostic devices. My degree is in mechanical engineering, and I made MEP and BIM models before I moved to R&D. Ask me about ESP32 firmware, KiCad layouts or Raspberry Pi vision.

## Projects

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-photo-wall-dark.svg">
  <img alt="How the LED photo wall works: a webcam watches a floor zone, a Raspberry Pi 4 counts the people with YOLOv8n and sends the count over Wi-Fi to an ESP32, and the ESP32 drops one lit block per person into a wall of 24 boxes." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-photo-wall-light.svg" width="100%">
</picture>

### Interactive LED photo wall

*Nov – Dec 2026. Raspberry Pi vision and ESP32 firmware.*

The controller and software for a 24-box LED photo wall. A webcam counts people in a floor zone, and one falling block drops per person, up to six.

- YOLOv8n person detection on a Raspberry Pi 4
- An ESP32 drives more than 3,000 LEDs over Wi-Fi
- 213 automated tests

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-color-connect-dark.svg">
  <img align="right" width="38%" alt="Three Color Connect cubes: two touch on pogo pins and pass a colour, and the third talks to them over ESP-NOW." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-color-connect-light.svg">
</picture>

### Color Connect

*Oct – Nov 2026. Motion-sensing ESP32 cubes.*

Electronics, firmware, ESP-NOW radio and a pogo-pin contact protocol. When cubes touch, the one that moved farthest passes its colour on. There is no master cube, so more cubes can join.

- Colour transfer in about 2 s on the three-cube prototype
- 376 automated checks under AddressSanitizer and UBSan
- Flash tools and a 40-page prototype guide

<br clear="right">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-colour-detector-dark.svg">
  <img align="right" width="38%" alt="A camera looks at a plaid shirt, a Raspberry Pi 4 finds its main colour in about 70 ms and a WS2811 LED strip shows that colour." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-colour-detector-light.svg">
</picture>

### Clothing colour detector

*Oct – Nov 2026. Raspberry Pi computer vision.*

Raspberry Pi 4, USB camera and WS2811 LED strip hardware, with MediaPipe and OpenCV detection, a custom SPI LED driver and a calibration web tool. It finds the main colour of a shirt, including plaid, in about 70 ms.

- A CIEDE2000 steady-colour rule cut strip changes from 18–29 to 0 per minute
- 154 automated tests

<br clear="right">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-voice-assistant-dark.svg">
  <img align="right" width="38%" alt="A microphone sends 16 kHz audio over I2S to an ESP32-S3, which sends it as one WAV file over an authenticated WebSocket to a Python server." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-voice-assistant-light.svg">
</picture>

### ESP32-S3 push-to-talk voice assistant

*Oct – Nov 2026. ESP-IDF firmware.*

Records 16 kHz audio over I²S from a ReSpeaker Lite into a 1.5 MiB PSRAM buffer, sends it as one WAV over an authenticated WebSocket and plays the reply.

- Python companion server with echo, fixed-reply and offline text-to-speech modes
- 74 automated tests, including full 30 s and 45 s exchanges on a real WebSocket

<br clear="right">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-line-follower-dark.svg">
  <img align="right" width="38%" alt="Drawing of the 150 by 150 mm line follower controller board with six IR sensors, two ADCs, an ESP32 module and a motor driver." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/project-line-follower-light.svg">
</picture>

### Line follower robot controller PCB

*Aug – Oct 2026. KiCad 9.*

ESP32-WROOM-32D, six TCRT5000 IR sensors on two ADS1115 ADCs, a TB6612FNG motor driver, an INA219 power monitor, an MPU6050 IMU and CP2102N auto-programming.

- 2S Li-ion power with a BMS and a TPS62132 buck converter
- 2-layer 150 × 150 mm layout with fabrication Gerbers and a 3D model

<br clear="right">

**Earlier projects:** [Two-wheeler accident detection and alert system](https://github.com/ShubhamSoni2699/Arduino_Projects/tree/master/Accident_Alert) (2022; Arduino, C++, MPU6050, SIM800L) and Samaritan, a community SOS system for women's safety (2023; Kotlin, PHP, MySQL, ESP8266).

## Experience

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/timeline-dark.svg">
  <img alt="Timeline: B.Tech in Mechanical Engineering at SKIT, Jaipur, 2019 to 2023; MEP engineer at Pinnacle Infotech Solutions, January to July 2025; R&amp;D engineer at Neuroequilibrium since August 2025." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/timeline-light.svg" width="100%">
</picture>

### R&D engineer, Neuroequilibrium

*Aug 2025 – now.*

- **Eye convergence tracker:** built hardware and software that measure objective convergence break points, in close agreement with subjective break reports.
- **Foot pressure analysis:** developed hardware and software to measure and analyse foot pressure.
- **Air caloric device:** wrote embedded firmware that shortened device cycle time and reduced bugs and operational issues during clinical use.
- **Dynamic balance assessment:** developed microcontroller firmware for real-time data acquisition and precise motor control.

### MEP engineer, Pinnacle Infotech Solutions

*Jan – Jul 2025.*

- Created 2D and 3D BIM models in AutoCAD, Revit, Navisworks and PIVDC, plus shop drawings and fabrication deliverables for manufacturing.

## Tech stack

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/stack-dark.svg">
  <img alt="Tech stack. Firmware: C, C++, ESP32, ESP-IDF, FreeRTOS, Arduino, Raspberry Pi; buses and links I2C, SPI, I2S, UART, Wi-Fi, ESP-NOW, WebSocket, OTA. Hardware and PCB: KiCad, 2-layer boards, Gerbers, IMU, ADC and IR sensors, current sensing, motor drivers, Li-ion and BMS. Vision and software: Python, OpenCV, MediaPipe, NumPy, YOLOv8, Linux, Docker, Git; tests with unittest, AddressSanitizer and UBSan. CAD and BIM: AutoCAD, Revit, Navisworks, FreeCAD." src="https://raw.githubusercontent.com/ShubhamSoni2699/ShubhamSoni2699/main/public/assets/profile/stack-light.svg" width="100%">
</picture>

<details>
<summary>Earlier web and app work</summary>
<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://skillicons.dev/icons?i=html,css,js,ts,react,redux,nodejs,express,bun,tailwind,bootstrap,jquery,mongodb,mysql,postgres,firebase,aws,gcp,kotlin,php,figma,blender,postman,npm&theme=dark&perline=12">
  <img alt="HTML, CSS, JavaScript, TypeScript, React, Redux, Node.js, Express, Bun, Tailwind CSS, Bootstrap, jQuery, MongoDB, MySQL, PostgreSQL, Firebase, AWS, Google Cloud, Kotlin, PHP, Figma, Blender, Postman, npm" src="https://skillicons.dev/icons?i=html,css,js,ts,react,redux,nodejs,express,bun,tailwind,bootstrap,jquery,mongodb,mysql,postgres,firebase,aws,gcp,kotlin,php,figma,blender,postman,npm&theme=light&perline=12">
</picture>

Also: Socket.io, JWT, React Router, React Query, React Hook Form, Nodemon, Pandas, Canva and GitHub Pages.

</details>

## Education

**B.Tech in Mechanical Engineering**, SKIT, Jaipur. 2019 – 2023, CGPA 8.75.

- NPTEL: Python for Data Science; Introduction to Internet of Things
- Runner-up, Robotics Club Ideathon, for a drowsiness-detection idea to prevent road accidents

## GitHub activity

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://streak-stats.demolab.com/?user=ShubhamSoni2699&hide_border=true&background=0d1117&stroke=30363d&ring=c83434&fire=e3b72e&currStreakNum=e6edf3&sideNums=e6edf3&currStreakLabel=f2eda1&sideLabels=9198a1&dates=9198a1">
  <img alt="GitHub contribution streak for ShubhamSoni2699" src="https://streak-stats.demolab.com/?user=ShubhamSoni2699&hide_border=true&background=ffffff&stroke=d0d7de&ring=008400&fire=840000&currStreakNum=1f2328&sideNums=1f2328&currStreakLabel=840000&sideLabels=59636e&dates=59636e" height="160">
</picture>

---

If my projects help you, you can support them on [Coindrop](https://coindrop.to/shubhamsoni2699), [Buy Me a Coffee](https://buymeacoffee.com/Mr.2608) or [PayPal](https://paypal.me/SSoni712).

<img alt="Profile views" src="https://komarev.com/ghpvc/?username=ShubhamSoni2699&label=Profile%20views&color=4d7fc4&style=flat-square">
