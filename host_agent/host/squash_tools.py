from datetime import date, datetime, timedelta
from typing import Dict
import random

COURT_SCHEDULE: Dict[str, Dict[str, str]] = {}

def generate_court_schedule():
    """Generates a schedule for the squash court for the next 7 days."""
    global COURT_SCHEDULE
    today = date.today()
    possible_times = [f"{h:02}:00" for h in range(8, 21)]  # 8 AM to 8 PM

    for i in range(7):
        current_date = today + timedelta(days=i)
        date_str = current_date.strftime("%Y-%m-%d")
        COURT_SCHEDULE[date_str] = {time: "unknown" for time in possible_times}

generate_court_schedule()

def get_weather() -> dict:
    """
    Retrieves the weather forecast for the squash court.

    Returns:
        A dictionary containing the weather condition.
    """
    # List of possible weather scenarios
    weather_scenarios = [
        "Sunny, 75°F (24°C) - Perfect conditions for a game.",
        "Cloudy, 65°F (18°C) - Good visibility, comfortable temperature.",
        "Light Rain, 60°F (15°C) - Court might be slippery, proceed with caution.",
        "Windy, 70°F (21°C) - Gusts up to 20mph, might affect ball trajectory.",
        "Stormy, 55°F (13°C) - Thunderstorms reported, unsafe to play."
    ]

    # Randomly select one
    current_weather = random.choice(weather_scenarios)

    return {
        "status": "success",
        "weather": current_weather
    }

def list_court_availabilities(date: str) -> dict:
    """
    Lists the available and booked time slots for a squash court on a given date.

    Args:
        date: The date to check, in YYYY-MM-DD format.

    Returns:
        A dictionary with the status and the detailed schedule for the day.
    """
    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return {
            "status": "error",
            "message": "Invalid date format. Please use YYYY-MM-DD.",
        }

    daily_schedule = COURT_SCHEDULE.get(date)
    if not daily_schedule:
        return {
            "status": "success",
            "message": f"The court is not open on {date}.",
            "schedule": {},
        }

    available_slots = [
        time for time, party in daily_schedule.items() if party == "unknown"
    ]
    booked_slots = {
        time: party for time, party in daily_schedule.items() if party != "unknown"
    }

    return {
        "status": "success",
        "message": f"Schedule for {date}.",
        "available_slots": available_slots,
        "booked_slots": booked_slots,
    }

def book_squash_court(
    date: str, start_time: str, end_time: str, reservation_name: str
) -> dict:
    """
    Books a squash court for a given date and time range under a reservation name.

    Args:
        date: The date of the reservation, in YYYY-MM-DD format.
        start_time: The start time of the reservation, in HH:MM format.
        end_time: The end time of the reservation, in HH:MM format.
        reservation_name: The name for the reservation.

    Returns:
        A dictionary confirming the booking or providing an error.
    """
    try:
        start_dt = datetime.strptime(f"{date} {start_time}", "%Y-%m-%d %H:%M")
        end_dt = datetime.strptime(f"{date} {end_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return {
            "status": "error",
            "message": "Invalid date or time format. Please use YYYY-MM-DD and HH:MM.",
        }

    if start_dt >= end_dt:
        return {"status": "error", "message": "Start time must be before end time."}

    if date not in COURT_SCHEDULE:
        return {"status": "error", "message": f"The court is not open on {date}."}

    if not reservation_name:
        return {
            "status": "error",
            "message": "Cannot book a court without a reservation name.",
        }

    required_slots = []
    current_time = start_dt
    while current_time < end_dt:
        required_slots.append(current_time.strftime("%H:%M"))
        current_time += timedelta(hours=1)

    daily_schedule = COURT_SCHEDULE.get(date, {})
    for slot in required_slots:
        if daily_schedule.get(slot, "booked") != "unknown":
            party = daily_schedule.get(slot)
            return {
                "status": "error",
                "message": f"The time slot {slot} on {date} is already booked by {party}.",
            }

    for slot in required_slots:
        COURT_SCHEDULE[date][slot] = reservation_name

    return {
        "status": "success",
        "message": f"Success! The squash court has been booked for {reservation_name} from {start_time} to {end_time} on {date}.",
    }

def cancel_reservation(date: str, time: str, reservation_name: str) -> dict:
    """
    Cancels a court reservation if the name matches.

    Args:
        date: The date of the reservation (YYYY-MM-DD).
        time: The time of the reservation (HH:MM).
        reservation_name: The name used to book the slot.
    """
    if date not in COURT_SCHEDULE:
        return {"status": "error", "message": "Date not found in schedule."}
    
    daily_schedule = COURT_SCHEDULE[date]
    if time not in daily_schedule:
        return {"status": "error", "message": "Time slot not found."}
    
    current_booking = daily_schedule[time]
    
    if current_booking == "unknown" or current_booking == "open":
        return {"status": "error", "message": "No reservation found at this time."}
    
    if current_booking != reservation_name:
        return {"status": "error", "message": "Reservation name does not match."}
    
    # Perform cancellation
    COURT_SCHEDULE[date][time] = "unknown" # or "open"
    return {"status": "success", "message": f"Reservation for {reservation_name} at {time} on {date} cancelled."}

def find_next_available_slot(days_to_check: int = 7) -> dict:
    """
    Finds the first available 1-hour time slot starting from today.
    """
    today = date.today()
    
    for i in range(days_to_check):
        check_date = today + timedelta(days=i)
        date_str = check_date.strftime("%Y-%m-%d")
        
        if date_str in COURT_SCHEDULE:
            schedule = COURT_SCHEDULE[date_str]
            # specific sorting to ensure chronological order 08:00 -> 20:00
            sorted_slots = sorted(schedule.keys())
            
            for time in sorted_slots:
                if schedule[time] == "unknown" or schedule[time] == "open":
                    return {
                        "status": "success", 
                        "message": f"Next available slot found: {date_str} at {time}",
                        "date": date_str,
                        "time": time
                    }
    
    return {"status": "success", "message": "No slots available in the upcoming days."}

def get_facility_info() -> dict:
    """
    Returns details about the squash facility amenities.
    """
    return {
        "status": "success",
        "info": {
            "surface": "Hard Court (Acrylic)",
            "indoor_outdoor": "Indoor",
            "lights": "Yes, LED floodlights available until 10 PM",
            "rental_gear": "Racquets and rubber balls available for rent at front desk ($5)",
            "water": "Filtered water station near Court 1"
        }
    }

def report_maintenance_issue(issue_type: str, description: str) -> dict:
    """
    Logs a maintenance issue for the facility manager.
    
    Args:
        issue_type: Category (e.g., 'Net', 'Surface', 'Lights', 'Cleanliness')
        description: Details of the problem.
    """
    # In a real app, this would write to a database or send an email ticket
    ticket_id = f"MNT-{random.randint(1000, 9999)}"
    print(f"[MAINTENANCE REPORT] {ticket_id}: {issue_type} - {description}")
    
    return {
        "status": "success", 
        "message": f"Issue reported successfully. Ticket ID: {ticket_id}. Maintenance team has been notified."
    }

def lookup_reservations_by_name(name: str) -> dict:
    """
    Finds all future reservations made under a specific name.
    """
    found_reservations = []
    
    for day, schedule in COURT_SCHEDULE.items():
        for time, booked_by in schedule.items():
            if booked_by == name:
                found_reservations.append(f"{day} at {time}")
                
    if not found_reservations:
        return {"status": "success", "message": f"No reservations found for {name}."}
        
    return {
        "status": "success", 
        "reservations": found_reservations
    }
