class Child {
  const Child({required this.id, required this.firstName, required this.name});
  final String id;
  final String firstName;
  final String name;

  Map<String, dynamic> toJson() => {'id': id, 'firstName': firstName, 'name': name};
  factory Child.fromJson(Map<String, dynamic> j) =>
      Child(id: '${j['id']}', firstName: '${j['firstName']}', name: '${j['name']}');
}

class Task {
  const Task({
    required this.id,
    required this.date,
    required this.title,
    required this.subtitle,
    required this.subject,
    required this.isExam,
    required this.done,
    required this.deleted,
  });
  final String id;
  final DateTime? date;
  final String title;
  final String subtitle;
  final String subject;
  final bool isExam;
  final bool done;
  final bool deleted;
}

class Lesson {
  const Lesson({
    required this.date,
    required this.hour,
    required this.start,
    required this.end,
    required this.subject,
    required this.teachers,
    required this.room,
    required this.substitute,
    required this.cancelled,
  });
  final DateTime? date;
  final int? hour;
  final String start;
  final String end;
  final String subject;
  final List<String> teachers;
  final String room;
  final bool substitute;
  final bool cancelled;
}

class Message {
  const Message({
    required this.id,
    required this.subject,
    required this.sender,
    required this.sent,
    required this.text,
    required this.unread,
    required this.attachments,
  });
  final String id;
  final String subject;
  final String sender;
  final DateTime? sent;
  final String text;
  final bool unread;
  final List<String> attachments;
}

/// Points for one competence, e.g. 5 of 6 circles in the register.
class Competence {
  const Competence({required this.name, required this.points, required this.description});
  final String name;
  final double? points;
  final String description;

  static const maxPoints = 6;
  String get pointsText => points == null ? '' : '${_fmt(points!)}/$maxPoints';
}

String _fmt(double v) => v == v.roundToDouble() ? v.toInt().toString() : v.toString();

class Grade {
  const Grade({
    required this.id,
    required this.date,
    required this.display,
    required this.value,
    required this.weight,
    required this.type,
    required this.description,
    this.title = '',
    this.competences = const [],
  });
  final String id;
  final DateTime? date;

  /// Classic grade as delivered ("7+"), empty for point ratings.
  final String display;

  /// Numeric classic grade for averages, null for point ratings.
  final double? value;
  final double weight;
  final String type;
  final String title;
  final String description;
  final List<Competence> competences;

  bool get isPoints => display.isEmpty && competences.any((c) => c.points != null);

  /// What the badge shows: "7+", "5/6", or "?" when nothing is known.
  String get badge {
    if (display.isNotEmpty) return display;
    final rated = competences.where((c) => c.points != null).toList();
    if (rated.isEmpty) return '?';
    final avg = rated.map((c) => c.points!).reduce((a, b) => a + b) / rated.length;
    return '${_fmt(double.parse(avg.toStringAsFixed(1)))}/${Competence.maxPoints}';
  }

  /// 0..1 for colouring: classic grades on the 4 to 10 scale, points out of 6.
  double? get score {
    if (value != null) return ((value! - 4) / 6).clamp(0, 1).toDouble();
    final rated = competences.where((c) => c.points != null).toList();
    if (rated.isEmpty) return null;
    return rated.map((c) => c.points!).reduce((a, b) => a + b) / rated.length / Competence.maxPoints;
  }
}

class Observation {
  const Observation({required this.id, required this.date, required this.type, required this.note});
  final String id;
  final DateTime? date;
  final String type;
  final String note;
}

class AbsenceDay {
  const AbsenceDay({
    required this.date,
    required this.lessons,
    required this.minutes,
    required this.justified,
    required this.note,
  });
  final DateTime? date;
  final int lessons;
  final int minutes;

  /// Observed: 2 = entschuldigt. Other values are not confirmed yet.
  final int? justified;
  final String note;
  bool get isJustified => justified == 2;
}

class Absences {
  const Absences({
    required this.count,
    required this.notJustified,
    required this.delayed,
    required this.percentage,
    required this.days,
    required this.future,
  });
  final int? count;
  final int? notJustified;
  final int? delayed;
  final double? percentage;
  final List<AbsenceDay> days;
  final List<AbsenceDay> future;
  static const empty = Absences(count: null, notJustified: null, delayed: null, percentage: null, days: [], future: []);
}

class SubjectGrades {
  const SubjectGrades({
    required this.id,
    required this.name,
    required this.grades,
    this.observations = const [],
    this.averageSemester,
    this.averageYear,
  });
  final String id;
  final String name;
  final List<Grade> grades;
  final List<Observation> observations;
  final double? averageSemester;
  final double? averageYear;

  /// Average of all competence points in this subject (out of 6).
  double? get pointsAverage {
    final pts = [
      for (final g in grades)
        for (final c in g.competences)
          if (c.points != null) c.points!
    ];
    return pts.isEmpty ? null : pts.reduce((a, b) => a + b) / pts.length;
  }

  /// Newest grade or observation, like the subject view in the register.
  DateTime? get lastEntry => [
        ...grades.map((g) => g.date),
        ...observations.map((o) => o.date),
      ].whereType<DateTime>().fold<DateTime?>(null, (a, b) => a == null || b.isAfter(a) ? b : a);

  /// The register's own average if it delivers one, else a weighted average.
  double? get average {
    if (averageSemester != null) return averageSemester;
    var sum = 0.0, weights = 0.0;
    for (final g in grades) {
      if (g.value == null || g.weight <= 0) continue;
      sum += g.value! * g.weight;
      weights += g.weight;
    }
    return weights == 0 ? null : sum / weights;
  }
}

class AppNotification {
  const AppNotification({
    this.objectId = '',
    required this.id,
    required this.title,
    required this.subtitle,
    required this.type,
    required this.sent,
  });
  final String id;
  final String title;
  final String subtitle;
  final String type;
  final DateTime? sent;

  /// For type "grade": the gradeId (getGrade), also the dashboard item id.
  final String objectId;
}

/// Everything the app shows for one child.
class ChildData {
  const ChildData({
    required this.tasks,
    required this.lessons,
    required this.messages,
    required this.subjects,
    required this.notifications,
    required this.fetchedAt,
    this.absences = Absences.empty,
  });
  final Absences absences;
  final List<Task> tasks;
  final List<Lesson> lessons;
  final List<Message> messages;
  final List<SubjectGrades> subjects;
  final List<AppNotification> notifications;
  final DateTime fetchedAt;
}
