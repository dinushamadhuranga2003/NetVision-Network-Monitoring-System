# NetVision – Real-Time Network Monitoring System

NetVision is a Python-based network monitoring system designed to monitor network connectivity, detect failures, analyze network performance and provide automated alerts through an interactive web dashboard.

## Key Features

- Real-time network connectivity monitoring
- Automatic gateway detection
- Network latency monitoring
- Packet loss analysis
- Upload and download traffic monitoring
- Interactive network topology
- Telegram failure and recovery notifications
- SQLite historical data storage
- Automated PDF network health reports
- Network incident tracking
- One-click application startup

## Technologies Used

| Technology | Purpose |
|------------|---------|
| Python | Backend and network monitoring |
| SQLite | Database management |
| HTML | Dashboard structure |
| CSS | User interface design |
| JavaScript | Interactive dashboard |
| ICMP | Network connectivity testing |
| psutil | Network traffic monitoring |
| Telegram Bot API | Automated notifications |
| ReportLab | PDF report generation |
| GitHub | Version control |

## System Architecture

```mermaid
flowchart TD
    A[Network Devices] --> B[Python Monitoring Engine]
    B --> C[(SQLite Database)]
    C --> D[Web Dashboard]
    C --> E[Telegram Alert System]
    C --> F[PDF Report Generator]
    D --> G[Network Topology]
    D --> H[Real-Time Graphs]
```

## Dashboard Features

- Network overview
- Live bandwidth graphs
- Connectivity history
- Device availability
- Network incident history
- Network performance statistics

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/dinushamadhuranga2003/NetVision-Network-Monitoring-System.git
```

### 2. Navigate to the project folder

```bash
cd NetVision-Network-Monitoring-System
cd NetVision
```

### 3. Create a virtual environment

```powershell
python -m venv venv
```

### 4. Install dependencies

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Start the application

```powershell
.\NetVision_Plus.cmd
```

### 6. Open the dashboard

http://127.0.0.1:8766

## Automated Alert System

NetVision provides Telegram notifications for:

- Network connectivity failures
- Wi-Fi gateway failures
- High network latency
- Network recovery

## Automated Network Reports

The system generates PDF reports containing:

- Network reachability statistics
- Average latency
- Packet loss analysis
- Network traffic graphs
- Incident history
- Recovery information

## Project Objectives

- Apply theoretical networking knowledge in a practical environment.
- Develop network monitoring and troubleshooting skills.
- Gain experience in Python network automation.
- Understand Network Operations Center (NOC) activities.
- Improve network performance analysis skills.

## Skills Demonstrated

- Computer Networking
- Network Troubleshooting
- Network Automation
- Python Programming
- Database Management
- Network Performance Analysis
- API Integration
- Data Visualization

## Author

**Dinusha Madhuranga**

Network Technology Undergraduate

Interested in Network Engineering, Network Automation,
Cybersecurity and Cloud Computing.

[GitHub Profile](https://github.com/dinushamadhuranga2003)
