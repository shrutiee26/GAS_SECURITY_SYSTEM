import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import os

def set_cell_background(cell, fill_hex):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill_hex)
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('w:top', top), ('w:bottom', bottom), ('w:left', left), ('w:right', right)]:
        node = OxmlElement(m)
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_document():
    doc = docx.Document()

    # Page Margins
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    # Styles
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Calibri'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(40, 44, 52)

    # Title
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_title = p_title.add_run("IoT-Based Smart Gas Safety, Weight Monitoring &\nBiometric Access Control System")
    run_title.font.name = 'Arial'
    run_title.font.size = Pt(22)
    run_title.font.bold = True
    run_title.font.color.rgb = RGBColor(16, 44, 87) # Deep Blue

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = p_sub.add_run("Comprehensive Technical Architecture, Workflow & Viva/External Exam Guide")
    run_sub.font.name = 'Calibri'
    run_sub.font.size = Pt(13)
    run_sub.font.italic = True
    run_sub.font.color.rgb = RGBColor(53, 95, 142)

    doc.add_paragraph() # spacing

    # Callout Box - Executive Summary
    table_sum = doc.add_table(rows=1, cols=1)
    table_sum.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell_sum = table_sum.rows[0].cells[0]
    cell_sum.width = Inches(6.8)
    set_cell_background(cell_sum, "EBF3FA")
    set_cell_margins(cell_sum, 140, 140, 200, 200)
    p_box = cell_sum.paragraphs[0]
    r_box_title = p_box.add_run("PROJECT HIGHLIGHTS & ABSTRACT:\n")
    r_box_title.bold = True
    r_box_title.font.size = Pt(11)
    r_box_title.font.color.rgb = RGBColor(16, 44, 87)
    r_box_desc = p_box.add_run(
        "This project is a multi-tier IoT and Web system combining an ESP32 microcontroller with a high-performance Python FastAPI backend and a responsive glassmorphic web dashboard. "
        "It achieves three core objectives: (1) Dual-layer security access control using physical 4x4 matrix keypad scanning and WebAuthn laptop biometric verification, controlling a persistent servo-driven valve mechanism and status LED; "
        "(2) Continuous real-time hazardous gas/smoke monitoring via an MQ-2 sensor with 5-sample noise filtering, 30s thermal warm-up guard, and an urgent non-blocking pulsing buzzer alarm; "
        "(3) Real-time simulated LPG cylinder weight tracking calibrated to standard 15.3 kg full capacity, complete with consumption forecasting, rapid-loss leak detection, interactive SVG liquid animations, and one-click Excel CSV audit log exporting."
    )
    r_box_desc.font.size = Pt(10.5)

    doc.add_paragraph()

    # Function to add styled Section Headings
    def add_section_header(title, number=""):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(16)
        h.paragraph_format.space_after = Pt(6)
        h.paragraph_format.keep_with_next = True
        r = h.add_run(f"{number} {title}")
        r.font.name = 'Arial'
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(16, 44, 87)
        # Add bottom border/separator line visually
        p_line = doc.add_paragraph()
        p_line.paragraph_format.space_before = Pt(0)
        p_line.paragraph_format.space_after = Pt(6)
        r_line = p_line.add_run("―" * 55)
        r_line.font.color.rgb = RGBColor(180, 200, 220)
        r_line.font.size = Pt(8)

    # Function to add Subheadings
    def add_sub_header(title):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(10)
        h.paragraph_format.space_after = Pt(4)
        h.paragraph_format.keep_with_next = True
        r = h.add_run(title)
        r.font.name = 'Arial'
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = RGBColor(30, 80, 130)

    # -------------------------------------------------------------
    # SECTION 1: SYSTEM ARCHITECTURE
    # -------------------------------------------------------------
    add_section_header("SYSTEM ARCHITECTURE & HARDWARE-SOFTWARE INTEGRATION", "1.")
    
    p = doc.add_paragraph()
    p.add_run(
        "The complete system operates across three distinct architectural layers that communicate continuously over local Wi-Fi:\n"
    )

    p1 = doc.add_paragraph(style='List Bullet')
    r = p1.add_run("1. Hardware Layer (ESP32 Edge Microcontroller): ")
    r.bold = True
    p1.add_run(
        "Directly interfaces with physical sensors and actuators (Keypad, MQ-2 sensor, Servo motor, Buzzer, External LED). It acts as an autonomous embedded web server (port 80) and a UDP telemetry broadcaster (port 4210)."
    )

    p2 = doc.add_paragraph(style='List Bullet')
    r = p2.add_run("2. Middleware / Server Layer (Python FastAPI): ")
    r.bold = True
    p2.add_run(
        "Runs on the user's laptop. It listens on UDP port 4210 for incoming real-time sensor packets, maintains thread-safe system state (SystemState), runs background consumption/leak monitoring loops, manages JSON persistent stores, and exposes REST endpoints and WebSockets."
    )

    p3 = doc.add_paragraph(style='List Bullet')
    r = p3.add_run("3. Presentation Layer (Glassmorphic Web Dashboard): ")
    r.bold = True
    p3.add_run(
        "Renders a 3-column responsive desktop UI. It establishes a two-way WebSocket (/ws/client) to mirror hardware keystrokes and gas telemetry with zero polling latency, triggers native laptop biometrics (WebAuthn), displays live Chart.js graphs, renders SVG gas level animations, and allows CSV log export."
    )

    add_sub_header("Hardware Pin Mapping & Schematic Reference")
    
    # Table for Pin Configuration
    table_pins = doc.add_table(rows=1, cols=4)
    table_pins.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Component", "ESP32 GPIO Pin", "Direction / Type", "Functional Description"]
    for i, h_text in enumerate(headers):
        cell = table_pins.rows[0].cells[i]
        set_cell_background(cell, "1E3A8A")
        set_cell_margins(cell, 80, 80, 100, 100)
        p = cell.paragraphs[0]
        r = p.add_run(h_text)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(255, 255, 255)

    pin_data = [
        ("4x4 Matrix Keypad Rows", "GPIO 13, 12, 14, 27", "Input (Internal Pull-up)", "Matrix row scan lines"),
        ("4x4 Matrix Keypad Cols", "GPIO 26, 25, 33, 32", "Output (Strobe low)", "Matrix column strobe lines"),
        ("Servo Motor (Valve Lock)", "GPIO 18", "PWM Output (50 Hz)", "0° = Closed/Locked, 90° = Open/Unlocked"),
        ("MQ-2 Gas / Smoke Sensor", "GPIO 34", "Analog Input (ADC1_CH6)", "Reads smoke/LPG concentration (0-4095 ADC)"),
        ("Buzzer Alarm", "GPIO 21", "Digital Output", "Non-blocking pulsing beep on gas hazard / chirps"),
        ("External Status LED", "GPIO 16", "Digital Output", "Lights up (HIGH) when valve is opened"),
        ("Onboard Status LED", "GPIO 2", "Digital Output", "Diagnostic indicator synchronized with valve state")
    ]

    for row_idx, data in enumerate(pin_data):
        row = table_pins.add_row()
        bg_col = "F8FAFC" if row_idx % 2 == 0 else "FFFFFF"
        for i, val in enumerate(data):
            cell = row.cells[i]
            set_cell_background(cell, bg_col)
            set_cell_margins(cell, 60, 60, 80, 80)
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.size = Pt(9)
            if i == 0:
                r.bold = True

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 2: HOW KEYPAD DETECTION WORKS AT HARDWARE LEVEL
    # -------------------------------------------------------------
    add_section_header("HOW KEYPAD DETECTION WORKS AT THE HARDWARE LEVEL", "2.")
    
    p = doc.add_paragraph()
    p.add_run(
        "A common examiner question is: "
    )
    r_q = p.add_run("\"How can 16 distinct buttons be read using only 8 microcontroller pins without 16 individual wires?\"\n")
    r_q.bold = True
    r_q.font.color.rgb = RGBColor(180, 40, 40)
    p.add_run(
        "Here is the exact step-by-step physical and software mechanism:\n"
    )

    p_mat = doc.add_paragraph()
    p_mat.add_run("1. Matrix Layout Principle:\n").bold = True
    p_mat.add_run(
        "The 16 keys (0-9, A-D, *, #) are arranged on a 4-row by 4-column grid. Key switches sit at the intersections of rows and columns. "
        "Row pins (GPIO 13, 12, 14, 27) are configured as digital inputs with pull-up resistors (normally HIGH). "
        "Column pins (GPIO 26, 25, 33, 32) are configured as outputs.\n"
    )

    p_scan = doc.add_paragraph()
    p_scan.add_run("2. The Sequential Scanning Algorithm:\n").bold = True
    p_scan.add_run(
        "• Idle State: All 4 column pins are set HIGH. All 4 row pins read HIGH due to pull-up.\n"
        "• Column Strobing: The microcontroller pulls Column 0 LOW while keeping Columns 1, 2, 3 HIGH.\n"
        "• Row Reading: It immediately checks the states of Row 0, 1, 2, 3. If any key in Column 0 is pressed, its physical metal contact bridges the row to the column, pulling that specific row pin LOW.\n"
        "• Cycle: Next, Column 0 is returned HIGH, and Column 1 is pulled LOW. The rows are read again. This cycle repeats across all 4 columns thousands of times per second.\n"
        "• Key Resolution: If Column 1 is LOW and Row 2 reads LOW, the intersection identifies the key as '8'.\n"
        "• Debouncing: The Keypad library introduces a 10-20 ms debounce window to avoid false triggers caused by mechanical spring vibration."
    )

    p_flow = doc.add_paragraph()
    p_flow.add_run("3. Telemetry Stream to Laptop:\n").bold = True
    p_flow.add_run(
        "As soon as a valid key is resolved by the keypad.getKey() routine, the ESP32 serializes the event into a JSON UDP packet: "
        "{\"event\":\"key_press\",\"key\":\"5\",\"entered_length\":1} and broadcasts it over UDP port 4210. "
        "The Python discovery server picks up this packet and forwards it across the WebSocket to the web dashboard, updating the virtual LCD display instantly."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 3: HOW ESP32 AND LAPTOP CONNECT
    # -------------------------------------------------------------
    add_section_header("HOW THE ESP32 AND LAPTOP CONNECT & COMMUNICATE", "3.")

    p = doc.add_paragraph()
    p.add_run(
        "A critical viva question is: "
    )
    r_q2 = p.add_run("\"How do the laptop and ESP32 find each other without hardcoding dynamic IP addresses that change on every Wi-Fi connection?\"\n")
    r_q2.bold = True
    r_q2.font.color.rgb = RGBColor(180, 40, 40)
    p.add_run(
        "Our system implements a resilient, self-healing Dual Protocol Architecture (UDP Broadcast + mDNS + REST + WebSocket):\n"
    )

    add_sub_header("Phase A: Local Network Auto-Discovery (UDP Broadcast)")
    p_disc = doc.add_paragraph()
    p_disc.add_run(
        "1. Both the ESP32 and the laptop connect to the same Wi-Fi router or laptop mobile hotspot (default SSID: 'ESP_NETWORK').\n"
        "2. The ESP32 immediately joins the local network and receives a dynamic IP address via DHCP (e.g., 192.168.1.105).\n"
        "3. Every 5 seconds (or upon booting), the ESP32 broadcasts a UDP beacon packet to 255.255.255.255 on port 4210 containing: "
        "{\"device\":\"esp32_smart_lock\",\"ip\":\"192.168.1.105\",\"port\":80,\"state\":\"LOCKED\"}.\n"
        "4. The Python discovery background thread (discovery.py) listens on port 4210. When it receives this beacon, it parses the IP, caches it in memory, updates .env (ESP32_IP=192.168.1.105), and marks the hardware as ONLINE.\n"
        "5. If the laptop server starts before the ESP32, it broadcasts a DISCOVER_ESP32 probe packet to force the ESP32 to reply immediately."
    )

    add_sub_header("Phase B: Multi-Cast DNS (mDNS) Fallback")
    p_mdns = doc.add_paragraph()
    p_mdns.add_run(
        "The ESP32 registers the human-readable hostname 'esp32-lock.local' via the ESPmDNS library. "
        "If UDP broadcast packets are filtered by strict corporate Wi-Fi firewalls, the Python server falls back to resolving http://esp32-lock.local/."
    )

    add_sub_header("Phase C: Bidirectional Command & Live Telemetry")
    p_comm = doc.add_paragraph()
    p_comm.add_run(
        "• ESP32 to Laptop (Push): Asynchronous sensor events (MQ-2 gas levels, buzzer alerts, keypad clicks) are blasted via UDP to port 4210. UDP is chosen for low-overhead, sub-millisecond transmission.\n"
        "• Laptop to ESP32 (Pull / Control): When the user unlocks the valve via biometrics or dashboard buttons, the Python backend executes an HTTP GET/POST request using httpx.AsyncClient to http://<ESP32_IP>/unlock. The ESP32 WebServer handles this route and moves the servo."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 4: SERVO VALVE & HARDWARE ACTUATION
    # -------------------------------------------------------------
    add_section_header("SERVO MOTOR DOOR/VALVE MECHANISM & PIN 16/21 ACTUATION", "4.")

    p_srv = doc.add_paragraph()
    p_srv.add_run("Persistent Valve State vs Auto-Relock Timeout:\n").bold = True
    p_srv.add_run(
        "Standard smart locks typically relock automatically after 3 to 5 seconds. However, in gas pipeline systems, a supply valve MUST stay continuously open during cooking, heating, or industrial processes. "
        "Therefore, our firmware implements a PERSISTENT STATE MACHINE:\n"
        "• Locked Position: Servo writes 0° (PWM duty cycle approx 500 µs). External LED (GPIO 16) is set LOW (OFF).\n"
        "• Unlocked Position: Servo rotates to 90° (PWM duty cycle approx 1500 µs). External LED (GPIO 16) is set HIGH (ON). The buzzer (GPIO 21) sounds a 120 ms welcome confirmation chirp.\n"
        "• The valve remains open at 90° indefinitely until explicitly locked by pressing '*', '#', or 'D' on the physical keypad, or by clicking 'Lock Door' on the dashboard."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 5: MQ-2 GAS SENSOR & BUZZER
    # -------------------------------------------------------------
    add_section_header("MQ-2 GAS/SMOKE DETECTION & PULSING BUZZER ALARM", "5.")

    p_mq = doc.add_paragraph()
    p_mq.add_run("1. Physical Working of the MQ-2 Sensor:\n").bold = True
    p_mq.add_run(
        "The MQ-2 contains an internal SnO2 (Tin Dioxide) sensing layer and a micro-heater coil. In clean air, SnO2 has low donor electrons and high electrical resistance. "
        "When combustible gases (LPG, Propane, Methane, Smoke) contact the heated surface, gas molecules adsorb onto oxygen ions, releasing trapped electrons back into the conduction band. "
        "This drastically lowers electrical resistance, producing a proportional analog voltage rise across an onboard load resistor. "
        "The ESP32 reads this analog voltage on GPIO 34 (12-bit ADC, resolution 0 to 4095)."
    )

    p_mq2 = doc.add_paragraph()
    p_mq2.add_run("2. Engineering Solutions to Sensor Pitfalls:\n").bold = True
    p_mq2.add_run(
        "• 30-Second Warm-up Guard: When cold, the heating coil requires 20-30 seconds to reach operating temperature (around 300°C), causing false high initial readings. The firmware skips alerts during the first 30,000 ms after boot.\n"
        "• 5-Sample Moving Average Filter: Raw analog ADC reads can fluctuate due to electrical switching noise. The checkGasSensor() function takes 5 consecutive analog samples 2 ms apart and averages them.\n"
        "• Threshold Calibration: Set to 1400 ADC. Clean air reads 300-800 ADC. Smoke or gas leaks quickly exceed 1400 ADC.\n"
        "• Non-Blocking Buzzer Pulse (handleBuzzerPulse()): Active buzzers sound continuously if driven purely HIGH, which sounds shrill and overheats the buzzer coil. Our loop() executes a non-blocking 250 ms ON / 350 ms OFF pulse pattern based on millis(), allowing concurrent keypad and Wi-Fi handling without freezing delay() calls."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 6: LAPTOP BIOMETRIC FINGERPRINT INTEGRATION
    # -------------------------------------------------------------
    add_section_header("LAPTOP BIOMETRIC FINGERPRINT SCANNING & VERIFICATION", "6.")

    p_bio = doc.add_paragraph()
    p_bio.add_run(
        "Examiner Question: "
    )
    r_q3 = p_bio.add_run("\"How can a browser webpage access the physical fingerprint sensor on a laptop to trigger a hardware servo?\"\n")
    r_q3.bold = True
    r_q3.font.color.rgb = RGBColor(180, 40, 40)

    p_bio_step = doc.add_paragraph()
    p_bio_step.add_run("The W3C Web Authentication (WebAuthn) & Windows Hello Pipeline:\n").bold = True
    p_bio_step.add_run(
        "1. User Action: The user clicks 'Scan Laptop Fingerprint' on the dashboard.\n"
        "2. Browser API Call: The JavaScript controller calls navigator.credentials.create() with authenticatorAttachment: 'platform' and userVerification: 'required'.\n"
        "3. Operating System Intervention: The browser requests Windows Hello (or Touch ID on macOS). The OS immediately suspends browser control and pops up the native Windows Hello biometric scanning dialog.\n"
        "4. Fingerprint Verification: The user touches their finger to the laptop's physical biometric sensor. The hardware biometric coprocessor matches the live minutiae points against enrolled Windows Hello templates.\n"
        "5. Cryptographic Assertion: If valid, Windows Hello signs a cryptographic challenge using its private key stored inside the laptop TPM (Trusted Platform Module) and returns a verified credential token.\n"
        "6. Backend Validation: JavaScript posts this verified assertion to /api/fingerprint/verify-laptop. The server verifies that registered user profiles exist in fingerprints.json, logs the event, and issues the /unlock command to the ESP32.\n"
        "7. Rejection of Wrong Finger: If an unregistered finger touches the laptop sensor, Windows Hello rejects it natively with a NotAllowedError, blocking any API call and keeping the gas valve locked at 0°."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 7: SIMULATED LPG CYLINDER WEIGHT TRACKING
    # -------------------------------------------------------------
    add_section_header("SIMULATED LPG CYLINDER WEIGHT TRACKING & LEAK DETECTION", "7.")

    p_lpg = doc.add_paragraph()
    p_lpg.add_run(
        "Why Simulation? Heavy load cells (HX711 50kg) are expensive, bulky, and hazardous for indoor desktop demonstrations. "
        "Our system incorporates an exact mathematical consumption model calibrated to standard 15.3 kg domestic cylinders:\n"
    )

    p_lpg_math = doc.add_paragraph()
    p_lpg_math.add_run("Mathematical Model & Equations:\n").bold = True
    p_lpg_math.add_run(
        "• Full Weight Standard: W_full = 15.3 kg\n"
        "• Fill Percentage: P_gas = (W_current / 15.3) * 100%\n"
        "• Burn Rate (Stove Active): R_burn = 0.35 kg/hour (standard two-burner LPG stove). Every 60s tick decrements: ΔW = 0.35 / 60 ≈ 0.00583 kg.\n"
        "• Forecasting: Days_left = W_current / 0.45 kg/day (average domestic usage rate).\n"
        "• Rapid Loss Leak Detection: If weight drops ΔW ≥ 0.5 kg within 60 seconds (or upon clicking 'Simulate Gas Leak'), state.weight_leak_alert triggers, flashing red alert badges and broadcasting WebSocket warnings.\n"
        "• Animated SVG Graphic: An SVG cylinder on the dashboard features a dynamic liquid clipping rectangle that shrinks in real-time as weight drops, changing color from Blue (>50%) to Amber (20-50%) to Red (<20%)."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 8: EXCEL CSV AUDIT LOG EXPORT
    # -------------------------------------------------------------
    add_section_header("AUDIT LOGGING & EXCEL CSV EXPORTING", "8.")

    p_csv = doc.add_paragraph()
    p_csv.add_run(
        "For compliance, industrial safety regulations require immutable records of gas valve unlocks, smoke alarms, and cylinder leak warnings. "
        "The system maintains an in-memory chronological buffer of up to 500 events.\n\n"
        "Clicking '📊 Export CSV' triggers GET /api/logs/export-csv. The server encodes the log entries into an RFC 4180 CSV stream prefixed with a UTF-8 Byte Order Mark (\\ufeff). "
        "This BOM tells Microsoft Excel to automatically interpret character encodings and format columns correctly without corrupting symbols. "
        "Exported columns include: Log ID, Date, Time, Full Timestamp, Event Type, Severity, Source, Message, Gas Cylinder Weight (kg), Gas Sensor ADC, and Servo State."
    )

    doc.add_paragraph()

    # -------------------------------------------------------------
    # SECTION 9: TOP 15 EXTERNAL EXAMINER VIVA QUESTIONS & ANSWERS
    # -------------------------------------------------------------
    add_section_header("TOP 15 EXTERNAL EXAMINER VIVA QUESTIONS & ANSWERS", "9.")

    viva_qa = [
        ("Q1: Why did you use UDP broadcast instead of plain HTTP for sensor telemetry?",
         "A1: HTTP requires a full TCP 3-way handshake (SYN, SYN-ACK, ACK) and heavy HTTP header overhead for every single reading, which causes lag when reading keypad presses and continuous gas spikes. UDP is connectionless and lightweight; the ESP32 sends telemetry packets in under 1 ms directly to the broadcast subnet without blocking sensor loops."),
        
        ("Q2: What happens if the ESP32 loses Wi-Fi connectivity during operation?",
         "A2: The ESP32 loop() includes an autonomous reconnection watchdog. Every 10 seconds, if WiFi.status() != WL_CONNECTED, it automatically calls WiFi.reconnect(). Furthermore, local safety functions (MQ-2 gas sensing, local buzzer alarm, and matrix keypad PIN verification) run locally on the chip and continue operating even if Wi-Fi is completely down."),

        ("Q3: How does the server know which IP address belongs to the ESP32 when DHCP changes it?",
         "A3: The ESP32 broadcasts a UDP beacon on port 4210 every 5 seconds containing its JSON payload: {\"device\":\"esp32_smart_lock\",\"ip\":\"...\"}. The Python discovery_manager receives this packet, updates the dynamic IP in state and in the .env file, and targets that exact IP for any future /unlock or /lock calls."),

        ("Q4: Why does the servo not relock automatically after a few seconds?",
         "A4: This system simulates a gas supply line valve, not an apartment door latch. If a gas valve closed after 3 seconds, the stove burner would starve of gas and extinguish. It must remain in the persistent UNLOCKED (90°) state until explicitly commanded to lock by the authorized user or emergency safety routine."),

        ("Q5: What is the purpose of the 5-sample averaging in the MQ-2 analog read?",
         "A5: High-impedance analog lines on ESP32 ADC1 pins are susceptible to electromagnetic interference and power supply ripple. Taking 5 samples 2 ms apart filters out transient high-frequency noise spikes, preventing false positive gas alarms."),

        ("Q6: Why is there a 30-second warm-up guard for the MQ-2 sensor?",
         "A6: The MQ-2 relies on an internal chemical heating coil to reach 300°C for proper SnO2 reduction. During cold boot, the cold heater gives an erratic baseline reading that can spike above the threshold. Skipping alerts for the first 30 seconds ensures stable sensor calibration."),

        ("Q7: How is laptop biometric authentication more secure than entering a PIN?",
         "A7: A 4-digit PIN can be observed via shoulder surfing or brute-forced. Laptop biometrics utilize FIDO2 / WebAuthn standards where minutiae points never leave the hardware enclave (TPM). The browser only receives a signed cryptographic assertion confirming the biometric match."),

        ("Q8: Why does the buzzer pulse instead of ringing continuously during a gas hazard?",
         "A8: Continuous DC signals on active buzzers cause acoustic fatigue, can burn out small electromagnetic coils, and block processor cycles if implemented with delay(). Our non-blocking millis() timer creates an urgent pulsing beep pattern (250 ms ON / 350 ms OFF) without stopping the ESP32 loop."),

        ("Q9: What is the significance of the 15.3 kg cylinder figure?",
         "A9: 15.3 kg represents the standard commercial net weight of LPG gas filled inside domestic cylinders in many countries (such as 14.2 kg to 15.3 kg domestic cylinders). We use this as our full capacity baseline (100%)."),

        ("Q10: How does the leak detection algorithm differentiate normal cooking from a leak?",
         "A10: Cooking on a standard two-burner stove consumes gas at approximately 0.35 kg per hour (approx 0.0058 kg/minute). A physical pipe rupture or leak causes a rapid mass discharge. Our algorithm flags a leak if weight drops ≥ 0.5 kg in 60 seconds—nearly 100 times faster than normal stove consumption."),

        ("Q11: What is the role of WebSockets in the dashboard?",
         "A11: Unlike traditional HTTP polling (where the client asks the server for updates every second, wasting bandwidth), WebSockets keep a single persistent full-duplex TCP socket open. The moment an event occurs on the ESP32, the server pushes it to all connected browsers in under 10 ms."),

        ("Q12: Why did you add a UTF-8 BOM to the exported CSV file?",
         "A12: When Microsoft Excel opens standard CSV files, it defaults to the legacy Windows ANSI (cp1252) encoding unless a 3-byte UTF-8 Byte Order Mark (\\ufeff) is present at the beginning of the file. Adding the BOM ensures special characters, emojis, and symbols display cleanly across all versions of Excel."),

        ("Q13: Why is GPIO 34 chosen for the MQ-2 analog pin rather than GPIO 4 or 15?",
         "A13: On the ESP32, ADC2 pins (GPIO 0, 2, 4, 12-15, 25-27) cannot be used for analog reads when the Wi-Fi subsystem is active because the Wi-Fi driver uses the ADC2 peripheral. GPIO 34 belongs to ADC1 (ADC1_CH6), which works completely independently of Wi-Fi."),

        ("Q14: What would happen if someone enters an invalid PIN or unregistered fingerprint?",
         "A14: The server evaluates the input against authorized stores. If invalid, it logs a FINGERPRINT_REJECTED / KEYPAD_SUBMIT event with an 'error' severity, sounds an error audio tone in the browser, and keeps the servo locked at 0°."),

        ("Q15: If the laptop is shut down, can the system still protect against gas leaks?",
         "A15: Yes. The ESP32 is a self-contained embedded controller. Even if the laptop server or network is completely disconnected, the ESP32's onboard code continuously checks GPIO 34 and immediately sounds the physical buzzer on GPIO 21 if gas exceeds 1400 ADC.")
    ]

    for q_text, a_text in viva_qa:
        p_q = doc.add_paragraph()
        p_q.paragraph_format.space_before = Pt(8)
        p_q.paragraph_format.space_after = Pt(2)
        p_q.paragraph_format.keep_with_next = True
        r_q = p_q.add_run(q_text)
        r_q.bold = True
        r_q.font.color.rgb = RGBColor(16, 44, 87)

        p_a = doc.add_paragraph()
        p_a.paragraph_format.space_before = Pt(0)
        p_a.paragraph_format.space_after = Pt(6)
        r_a = p_a.add_run(a_text)
        r_a.font.color.rgb = RGBColor(40, 50, 60)

    # Output file
    output_path = r"c:\Users\Admin\Desktop\GAS\Smart_Gas_Safety_Project_Workflow_and_Viva_Guide.docx"
    doc.save(output_path)
    print(f"Document saved successfully at: {output_path}")

if __name__ == "__main__":
    create_document()

