"""Edge service of the IoT Garage (owners: Lukas; decision rules and access control: Luka).

- alpr_service:   camera -> plate detection (plate_detector) -> OCR -> garage/alpr/<gate>/event;
                  it also watches each lane and reports garage/alpr/<gate>/presence
- access_control: local entry/exit decisions, gate commands, parking sessions
Runs on the Jetson Orin Nano and keeps working without ThingsBoard.
"""
