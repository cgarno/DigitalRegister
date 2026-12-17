DOMAIN = "digitales_register"
CONF_BASE_URL = "base_url"
CONF_CHILD_NAME = "child_name"
CONF_STUDENT_ID = "student_id"
REGISTER_HOST_SUFFIX = ".digitalesregister.it"
PLATFORMS = ["sensor", "calendar", "event"]

# Removed in 0.10 (one parent login per child, see docs). Only read by the migration.
LEGACY_CONF_SWITCH_CHILD = "switch_child"
LEGACY_CONF_HANDLE_MESSAGES = "handle_messages"

# Polling (options)
CONF_SCAN_INTERVAL = "scan_interval"  # minutes during the day
CONF_NIGHT_INTERVAL = "night_interval"  # minutes at night / on days without lessons
CONF_NIGHT_START = "night_start"  # hour, e.g. 22
CONF_NIGHT_END = "night_end"  # hour, e.g. 6
CONF_QUIET_WITHOUT_LESSONS = "quiet_without_lessons"
DEFAULT_SCAN_INTERVAL = 10
DEFAULT_NIGHT_INTERVAL = 60
DEFAULT_NIGHT_START = 22
DEFAULT_NIGHT_END = 6
DEFAULT_QUIET_WITHOUT_LESSONS = True

# Exam reminder: fire digitales_register_exam_reminder this many days ahead.
CONF_EXAM_REMINDER_DAYS = "exam_reminder_days"
DEFAULT_EXAM_REMINDER_DAYS = 2

# Options stored in entry.options since 0.10 (before: entry.data).
OPTION_KEYS = (
    CONF_CHILD_NAME,
    CONF_STUDENT_ID,
    CONF_SCAN_INTERVAL,
    CONF_NIGHT_INTERVAL,
    CONF_NIGHT_START,
    CONF_NIGHT_END,
    CONF_QUIET_WITHOUT_LESSONS,
    CONF_EXAM_REMINDER_DAYS,
)

# Repair issue after this many failed polls in a row.
FAILURES_BEFORE_ISSUE = 6

# Subject details are only re-fetched when the overview changed, a new
# grade/observation was announced, or after this many minutes.
SUBJECT_DETAIL_MAX_AGE_MINUTES = 60

# HTTP
REQUEST_TIMEOUT_SECONDS = 30
REQUEST_RETRIES = 1  # extra attempts on 5xx / timeouts / connection errors
REQUEST_RETRY_DELAY_SECONDS = 3

# Events on the HA bus (unchanged names, used by existing automations).
EVENT_MESSAGE = "digitales_register_message"
EVENT_GRADE = "digitales_register_grade"
EVENT_OBSERVATION = "digitales_register_observation"
EVENT_HOMEWORK = "digitales_register_homework"
EVENT_SCHEDULE_CHANGE = "digitales_register_schedule_change"
EVENT_EXAM_REMINDER = "digitales_register_exam_reminder"
EVENT_ABSENCE = "digitales_register_absence"

SERVICE_MARK_MESSAGE_READ = "mark_message_read"
SERVICE_REFRESH = "refresh"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"
