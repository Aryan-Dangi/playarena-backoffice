"""Domain model classes for PlayArena Sports Academy.

OOP concepts demonstrated here:
  * Abstraction   - Person(ABC) with abstract get_role(); Reportable(ABC)
                    acts as an interface with abstract generate_report().
  * Inheritance   - Student(Person), Coach(Person, Reportable) call
                    super().__init__().
  * Encapsulation - public `name`, protected `_email`, private `__phone`
                    exposed through a @property with a validating setter.
  * Polymorphism  - get_role()/__str__() overridden per subclass and used
                    through one loop in demo_polymorphism().
  * "Overloading" - Payment.calculate_amount() (see the notes there).
Every class validates its data in __init__ and offers a from_row()
@classmethod that builds the object from a sqlite3.Row.
"""

import re
from abc import ABC, abstractmethod
from datetime import date, datetime

from app.exceptions import InvalidAgeError

# ---------------------------------------------------------------------
# Business constants
# ---------------------------------------------------------------------
MIN_AGE = 5
ADULT_AGE = 18
MIN_CAPACITY = 5
MAX_CAPACITY = 30

BATCH_STATUSES = ("Open", "Full", "Closed")
ENROLLMENT_STATUSES = ("Active", "Cancelled", "Completed")
PAYMENT_MODES = ("Cash", "UPI", "Card")

_PHONE_RE = re.compile(r"\d{10}")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


# ---------------------------------------------------------------------
# Small validation helpers shared by the classes
# ---------------------------------------------------------------------
def validate_phone(value, field="Phone"):
    """Return the phone as a string if it is exactly 10 digits, else raise ValueError."""
    text = "" if value is None else str(value).strip()
    if not _PHONE_RE.fullmatch(text):
        raise ValueError(f"{field} must be exactly 10 digits (got '{value}').")
    return text


def validate_email(value):
    text = "" if value is None else str(value).strip()
    if not _EMAIL_RE.fullmatch(text):
        raise ValueError(f"Email '{value}' is not a valid email address.")
    return text.lower()


def validate_name(value, field="Name"):
    text = "" if value is None else str(value).strip()
    if len(text) < 2:
        raise ValueError(f"{field} must have at least 2 characters.")
    return text


def to_date(value, field="Date"):
    """Accept a datetime.date or an ISO 'YYYY-MM-DD' string."""
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{field} must be a valid date in YYYY-MM-DD format (got '{value}').") from None


def calculate_age(dob, today=None):
    """Age in completed years on `today` (defaults to date.today())."""
    today = today or date.today()
    dob = to_date(dob, "Date of birth")
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _row_get(row, key, default=None):
    """Read an optional column from a sqlite3.Row (Row has no .get())."""
    return row[key] if key in row.keys() else default


# ---------------------------------------------------------------------
# Abstract base classes
# ---------------------------------------------------------------------
class Reportable(ABC):
    """Interface-style ABC: anything that can produce a one-line report."""

    @abstractmethod
    def generate_report(self):
        """Return a human readable report string."""


class Person(ABC):
    """Abstract base for every human in the system."""

    def __init__(self, name, email, phone, person_id=None):
        self.id = person_id
        self.name = validate_name(name)          # public
        self._email = validate_email(email)      # protected (by convention)
        self.__phone = None                      # private (name-mangled to _Person__phone)
        self.phone = phone                       # goes through the validating setter

    # -- encapsulated phone ------------------------------------------
    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self, value):
        self.__phone = validate_phone(value)

    # -- read-only access to the protected email -----------------------
    @property
    def email(self):
        return self._email

    @abstractmethod
    def get_role(self):
        """Return the role name of this person."""

    def __str__(self):
        return f"{self.name} ({self.get_role()})"


# ---------------------------------------------------------------------
# Concrete classes
# ---------------------------------------------------------------------
class Student(Person):
    """A student. Must be >= MIN_AGE; minors need an emergency contact."""

    def __init__(self, name, email, phone, date_of_birth, city,
                 emergency_contact_name=None, emergency_contact_phone=None,
                 student_id=None, today=None):
        super().__init__(name, email, phone, person_id=student_id)
        self.date_of_birth = to_date(date_of_birth, "Date of birth")
        self.validate_age(self.date_of_birth, today)
        self.city = validate_name(city, "City")

        ec_name = (emergency_contact_name or "").strip() or None
        ec_phone = (str(emergency_contact_phone).strip()
                    if emergency_contact_phone not in (None, "") else None)
        if self.is_minor(today) and not (ec_name and ec_phone):
            raise ValueError(
                f"Students under {ADULT_AGE} need an emergency contact name AND phone.")
        if bool(ec_name) != bool(ec_phone):
            raise ValueError("Emergency contact needs both a name and a phone (or neither).")
        self.emergency_contact_name = validate_name(ec_name, "Emergency contact name") if ec_name else None
        self.emergency_contact_phone = validate_phone(ec_phone, "Emergency contact phone") if ec_phone else None

    @staticmethod
    def validate_age(date_of_birth, today=None):
        """Raise InvalidAgeError if younger than MIN_AGE (or born in the future)."""
        dob = to_date(date_of_birth, "Date of birth")
        if dob > (today or date.today()):
            raise InvalidAgeError("Date of birth cannot be in the future.")
        age = calculate_age(dob, today)
        if age < MIN_AGE:
            raise InvalidAgeError(
                f"Student is {age} years old; minimum age is {MIN_AGE}.")
        return age

    def age(self, today=None):
        return calculate_age(self.date_of_birth, today)

    def is_minor(self, today=None):
        return self.age(today) < ADULT_AGE

    def get_role(self):
        return "Student"

    def __str__(self):
        minor = " minor" if self.is_minor() else ""
        return (f"[S{self.id}] {self.name}, {self.age()}y{minor}, {self.city}, "
                f"ph {self.phone}, {self.email}")

    @classmethod
    def from_row(cls, row):
        return cls(name=row["name"], email=row["email"], phone=row["phone"],
                   date_of_birth=row["date_of_birth"], city=row["city"],
                   emergency_contact_name=row["emergency_contact_name"],
                   emergency_contact_phone=row["emergency_contact_phone"],
                   student_id=row["student_id"])


class Coach(Person, Reportable):
    """A coach. Can report on the batches they run and revenue collected."""

    def __init__(self, name, email, phone, specialization=None,
                 coach_id=None, batch_count=0, revenue=0.0):
        super().__init__(name, email, phone, person_id=coach_id)
        self.specialization = (specialization or "General").strip()
        if int(batch_count) < 0 or float(revenue) < 0:
            raise ValueError("Batch count and revenue cannot be negative.")
        self.batch_count = int(batch_count)
        self.revenue = float(revenue)

    def get_role(self):
        return "Coach"

    def generate_report(self):
        return (f"Coach {self.name} ({self.specialization}): "
                f"{self.batch_count} batch(es), revenue Rs.{self.revenue:,.2f}")

    def __str__(self):
        return f"[C{self.id}] Coach {self.name} - {self.specialization}, ph {self.phone}"

    @classmethod
    def from_row(cls, row):
        return cls(name=row["name"], email=row["email"], phone=row["phone"],
                   specialization=row["specialization"], coach_id=row["coach_id"],
                   batch_count=_row_get(row, "batch_count", 0) or 0,
                   revenue=_row_get(row, "revenue", 0.0) or 0.0)


class Batch(Reportable):
    """A batch of one sport run by one coach, with a fixed fee and capacity."""

    def __init__(self, batch_id, sport_id, coach_id, batch_name, timing,
                 start_date, end_date, capacity, fee, status="Open",
                 enrolled_count=0, sport_name=None, coach_name=None):
        self.batch_id = batch_id
        self.sport_id = sport_id
        self.coach_id = coach_id
        self.batch_name = validate_name(batch_name, "Batch name")
        self.timing = validate_name(timing, "Timing")
        self.start_date = to_date(start_date, "Start date")
        self.end_date = to_date(end_date, "End date")
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date.")
        capacity = int(capacity)
        if not MIN_CAPACITY <= capacity <= MAX_CAPACITY:
            raise ValueError(f"Capacity must be between {MIN_CAPACITY} and {MAX_CAPACITY}.")
        self.capacity = capacity
        fee = float(fee)
        if fee <= 0:
            raise ValueError("Fee must be greater than 0.")
        self.fee = fee
        if status not in BATCH_STATUSES:
            raise ValueError(f"Status must be one of {BATCH_STATUSES}.")
        self.status = status
        self.enrolled_count = int(enrolled_count)
        self.sport_name = sport_name
        self.coach_name = coach_name

    def occupancy_percent(self):
        return round(100.0 * self.enrolled_count / self.capacity, 1)

    def is_full(self):
        return self.enrolled_count >= self.capacity

    def classify_occupancy(self):
        pct = self.occupancy_percent()
        if pct >= 80:
            return "High"
        elif pct >= 40:
            return "Medium"
        return "Low"

    def generate_report(self):
        return (f"Batch {self.batch_id} {self.batch_name} [{self.status}] "
                f"{self.enrolled_count}/{self.capacity} = {self.occupancy_percent()}% "
                f"({self.classify_occupancy()})")

    def __str__(self):
        return (f"[B{self.batch_id}] {self.batch_name} ({self.sport_name or self.sport_id}, "
                f"coach {self.coach_name or self.coach_id}) {self.timing} "
                f"fee Rs.{self.fee:,.0f} {self.enrolled_count}/{self.capacity} {self.status}")

    @classmethod
    def from_row(cls, row):
        return cls(batch_id=row["batch_id"], sport_id=row["sport_id"],
                   coach_id=row["coach_id"], batch_name=row["batch_name"],
                   timing=row["timing"], start_date=row["start_date"],
                   end_date=row["end_date"], capacity=row["capacity"],
                   fee=row["fee"], status=row["status"],
                   enrolled_count=_row_get(row, "enrolled_count", 0) or 0,
                   sport_name=_row_get(row, "sport_name"),
                   coach_name=_row_get(row, "coach_name"))


class Enrollment:
    """Junction between Student and Batch."""

    def __init__(self, student_id, batch_id, enrollment_date=None,
                 status="Active", enrollment_id=None):
        if student_id is None or batch_id is None:
            raise ValueError("Enrollment needs both a student and a batch.")
        self.enrollment_id = enrollment_id
        self.student_id = int(student_id)
        self.batch_id = int(batch_id)
        self.enrollment_date = to_date(enrollment_date or date.today(), "Enrollment date")
        if status not in ENROLLMENT_STATUSES:
            raise ValueError(f"Enrollment status must be one of {ENROLLMENT_STATUSES}.")
        self.status = status

    def __str__(self):
        return (f"[E{self.enrollment_id}] student {self.student_id} -> batch {self.batch_id} "
                f"on {self.enrollment_date.isoformat()} ({self.status})")

    @classmethod
    def from_row(cls, row):
        return cls(student_id=row["student_id"], batch_id=row["batch_id"],
                   enrollment_date=row["enrollment_date"], status=row["status"],
                   enrollment_id=row["enrollment_id"])


class Payment:
    """One instalment paid against an enrollment."""

    def __init__(self, enrollment_id, amount, mode, payment_date=None, payment_id=None):
        self.payment_id = payment_id
        if enrollment_id is None:
            raise ValueError("Payment needs an enrollment.")
        self.enrollment_id = int(enrollment_id)
        amount = float(amount)
        if amount <= 0:
            raise ValueError("Payment amount must be greater than 0.")
        self.amount = amount
        if mode not in PAYMENT_MODES:
            raise ValueError(f"Payment mode must be one of {PAYMENT_MODES}.")
        self.mode = mode
        self.payment_date = to_date(payment_date or date.today(), "Payment date")

    # -----------------------------------------------------------------
    # "Method overloading" in Python
    # -----------------------------------------------------------------
    # Java/C# let you write several methods with the same name and
    # different parameter lists. Python has no classic overloading:
    #   1. A class body is executed top to bottom, and `def` simply binds
    #      a name. A second `def calculate_amount(...)` would REPLACE the
    #      first one - only the last definition survives.
    #   2. Python is dynamically typed, so there are no declared parameter
    #      types for the interpreter to choose between at call time.
    # The Pythonic way is ONE method whose behaviour depends on the
    # arguments actually passed: default values (discount=0), keyword-only
    # arguments (scholarship=...) and, where needed, *args / **kwargs or
    # duck typing (here `fee` may be a number OR anything with a .fee,
    # such as a Batch object).
    #   calculate_amount(6000)                    -> 6000.0  (full fee)
    #   calculate_amount(6000, 500)               -> 5500.0  (flat discount)
    #   calculate_amount(6000, scholarship=25)    -> 4500.0  (25% scholarship)
    #   calculate_amount(6000, 500, scholarship=10) -> 4950.0 (both)
    #   calculate_amount(batch_obj)               -> batch_obj.fee
    @staticmethod
    def calculate_amount(fee, discount=0, *, scholarship=None):
        base = float(fee.fee) if hasattr(fee, "fee") else float(fee)
        if base <= 0:
            raise ValueError("Fee must be greater than 0.")
        discount = float(discount)
        if discount < 0 or discount > base:
            raise ValueError("Discount must be between 0 and the fee.")
        amount = base - discount
        if scholarship is not None:
            scholarship = float(scholarship)
            if not 0 <= scholarship <= 100:
                raise ValueError("Scholarship must be a percentage between 0 and 100.")
            amount = amount * (100 - scholarship) / 100
        return round(amount, 2)

    def __str__(self):
        return (f"[P{self.payment_id}] Rs.{self.amount:,.2f} via {self.mode} "
                f"on {self.payment_date.isoformat()} for enrollment {self.enrollment_id}")

    @classmethod
    def from_row(cls, row):
        return cls(enrollment_id=row["enrollment_id"], amount=row["amount"],
                   mode=row["mode"], payment_date=row["payment_date"],
                   payment_id=row["payment_id"])


# ---------------------------------------------------------------------
# Polymorphism demo
# ---------------------------------------------------------------------
def demo_polymorphism(people):
    """One loop over a mixed list of Students and Coaches.

    get_role() resolves to the subclass override at run time; only the
    objects that implement the Reportable interface are asked for a report.
    Returns the printed lines (handy for testing).
    """
    lines = []
    for person in people:
        line = f"{person.name:<12} role={person.get_role():<8}"
        if isinstance(person, Reportable):
            line += f" report: {person.generate_report()}"
        else:
            line += " (not Reportable)"
        lines.append(line)
        print(line)
    return lines
