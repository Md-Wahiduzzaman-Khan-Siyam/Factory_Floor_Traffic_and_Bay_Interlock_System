"""JunctionEngine: framework-agnostic core.
Input: events/commands/ticks/controller acks. Output: new junction state + audit entries.
No I/O, no sleep(), no clock access except the `now` passed in.
"""

class JunctionEngine:
    def handle_event(self, junction, event, now): ...        # VEHICLE_ARRIVED / VEHICLE_CLEARED
    def handle_command(self, junction, command, now): ...    # MANUAL_GREEN_REQUEST / RETURN_TO_AUTOMATIC
    def tick(self, junction, now): ...                       # advance timers / expire manual override
    def handle_ack(self, junction, ack, now): ...            # ACK / NACK / OFFLINE -> desired vs actual
