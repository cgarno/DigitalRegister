// Defensive parsing of the register's JSON, ported from the HA integration
// (discovery.py, coordinator.py, sensor.py). Response shapes are partly
// undocumented, so every accessor tolerates missing or differently typed data.
import 'dart:convert';

import '../models.dart';

Map<String, dynamic> _m(dynamic v) => v is Map ? v.cast<String, dynamic>() : {};
List<Map<String, dynamic>> _l(dynamic v) =>
    v is List ? v.whereType<Map>().map((e) => e.cast<String, dynamic>()).toList() : [];
String _s(dynamic v) => v == null ? '' : '$v';
bool _truthy(dynamic v) => v == true || v == 1 || v == '1';

const _childListKeys = {'children', 'childs', 'students', 'kids', 'pupils'};

Child? _person(Map<String, dynamic> o) {
  final id = o['id'] ?? o['studentId'] ?? o['userId'];
  if (id == null || '$id'.isEmpty) return null;
  final first = _s(o['firstName'] ?? o['firstname']).trim();
  final last = _s(o['lastName'] ?? o['lastname']).trim();
  final full = _s(o['fullName'] ?? o['name']).trim();
  if (first.isEmpty && last.isEmpty && full.isEmpty) return null;
  final name = [first, last].where((p) => p.isNotEmpty).join(' ');
  return Child(
    id: '$id',
    firstName: first.isNotEmpty ? first : full.split(' ').first,
    name: name.isNotEmpty ? name : full,
  );
}

/// Finds the children in a getConfig response (see discovery.py).
List<Child> extractChildren(dynamic config) {
  final found = <String, Child>{};
  void walk(dynamic v) {
    if (v is Map) {
      v.forEach((key, child) {
        final k = '$key'.toLowerCase();
        if (_childListKeys.contains(k) && child is List) {
          for (final item in _l(child)) {
            final p = _person(item);
            if (p != null) found.putIfAbsent(p.id, () => p);
          }
        } else if ({'student', 'child', 'currentchild'}.contains(k) && child is Map) {
          final p = _person(_m(child));
          if (p != null) found.putIfAbsent(p.id, () => p);
        }
        walk(child);
      });
    } else if (v is List) {
      v.forEach(walk);
    }
  }

  walk(config);
  if (found.isNotEmpty) return found.values.toList();

  final c = _m(config);
  final role = _s(c['role'] ?? c['roleName'] ?? c['type']).toLowerCase();
  if (role.contains('student') || role.contains('schüler') || _truthy(c['isStudent'])) {
    final p = _person({...c, 'id': c['studentId'] ?? c['userId'] ?? c['id']});
    if (p != null) return [p];
  }
  return [];
}

/// Quill delta JSON (used for message texts) to plain text.
String quillToText(dynamic value) {
  if (value == null) return '';
  dynamic data = value;
  if (value is String) {
    try {
      data = jsonDecode(value);
    } on FormatException {
      return value;
    }
  }
  final ops = data is Map ? data['ops'] : null;
  if (ops is! List) return value is String ? value : '';
  final buffer = StringBuffer();
  for (final op in ops) {
    if (op is! Map) continue;
    final insert = op['insert'];
    if (insert is String) {
      buffer.write(insert);
    } else if (insert is Map) {
      buffer.write('[Anhang]');
    }
  }
  return buffer.toString().trim();
}

DateTime? parseDate(dynamic v) {
  if (v == null) return null;
  return DateTime.tryParse('$v'.replaceFirst(' ', 'T'));
}

/// Homework and announced tests from the dashboard.
List<Task> dashboardTasks(List<Map<String, dynamic>> dashboard) {
  final tasks = <Task>[];
  for (final day in dashboard) {
    for (final item in _l(day['items'])) {
      final type = _s(item['type']);
      final isHomework = item['homework'] == 1 || type.toLowerCase() == 'homework';
      final isExam = type == 'gradeGroup' && !_truthy(item['homework']);
      if (!isHomework && !isExam) continue;
      final subject = item['subject'];
      final subjectName = subject is Map ? _s(subject['name']) : _s(subject);
      final kind = _s(item['title']).isNotEmpty ? _s(item['title']) : (isExam ? 'Prüfung' : 'Hausaufgabe');
      final text = _s(item['subtitle'] ?? item['subTitle']);
      tasks.add(Task(
        id: _s(item['id']),
        // Observed: homework carries its due date in "deadline".
        date: parseDate(item['deadline']) ?? parseDate(item['date'] ?? day['date']),
        // Observed: title is just "Hausaufgabe", the actual task is in subtitle.
        title: text.isEmpty ? kind : (isExam ? '$kind: $text' : text),
        subtitle: text.isNotEmpty ? kind : '',
        subject: subjectName.isNotEmpty ? subjectName : _s(item['label']),
        isExam: isExam,
        done: _truthy(item['checked']) || _truthy(item['done']),
        deleted: _truthy(item['deleted']),
      ));
    }
  }
  tasks.sort((a, b) => (a.date ?? DateTime(2100)).compareTo(b.date ?? DateTime(2100)));
  return tasks;
}

/// Lessons nested anywhere in calendar responses (isLesson == 1).
List<Lesson> extractLessons(List<dynamic> responses) {
  final raw = <String, Map<String, dynamic>>{};
  void walk(dynamic v) {
    if (v is Map) {
      if (v['isLesson'] == 1 && v['lesson'] is Map) {
        final l = _m(v['lesson']);
        final key = [l['date'], l['ttcid'], l['id'], l['hour'], _m(l['subject'])['id']].join('|');
        raw[key] = l;
        return;
      }
      v.values.forEach(walk);
    } else if (v is List) {
      v.forEach(walk);
    }
  }

  responses.forEach(walk);
  const cancelKeys = ['cancelled', 'isCancelled', 'canceled', 'deleted'];
  final lessons = raw.values.map((l) {
    String time(dynamic o) => o is Map ? _s(o['text']).padRight(5).substring(0, 5).trim() : '';
    final rooms = l['rooms'] ?? l['room'];
    String room = '';
    if (rooms is List) {
      room = rooms.map((r) => r is Map ? _s(r['name']) : _s(r)).where((r) => r.isNotEmpty).join(', ');
    } else if (rooms is Map) {
      room = _s(rooms['name']);
    } else {
      room = _s(rooms);
    }
    return Lesson(
      date: parseDate(l['date']),
      hour: int.tryParse(_s(l['hour'])),
      start: time(l['timeStartObject']),
      end: time(l['timeEndObject']),
      subject: _s(_m(l['subject'])['name']),
      teachers: _l(l['teachers'])
          .map((t) => '${_s(t['firstName'])} ${_s(t['lastName'])}'.trim())
          .where((t) => t.isNotEmpty)
          .toList(),
      room: room,
      substitute: _truthy(l['isSubstitute']),
      cancelled: cancelKeys.any((k) => _truthy(l[k])),
    );
  }).toList();
  lessons.sort((a, b) {
    final d = (a.date ?? DateTime(2100)).compareTo(b.date ?? DateTime(2100));
    return d != 0 ? d : (a.hour ?? 0).compareTo(b.hour ?? 0);
  });
  return lessons;
}

List<Message> parseMessages(List<Map<String, dynamic>> raw) => raw.map((m) {
      final read = m['timeRead'] ?? m['read'] ?? m['isRead'];
      return Message(
        id: _s(m['id']),
        subject: _s(m['subject']),
        sender: _s(m['fromName'] ?? m['sender']),
        sent: parseDate(m['timeSent'] ?? m['date']),
        text: quillToText(m['text']),
        unread: read == null || read == false || read == 0 || read == '',
        attachments: _l(m['submissions'])
            .map((s) => _s(s['originalName'] ?? s['file']))
            .where((s) => s.isNotEmpty)
            .toList(),
      );
    }).toList()
      ..sort((a, b) => (b.sent ?? DateTime(1970)).compareTo(a.sent ?? DateTime(1970)));

double? _num(dynamic v) {
  if (v is num) return v.toDouble();
  if (v is String) {
    // "7+" -> 7.25, "7-" -> 6.75, "7/8" -> 7.5, "7,5" -> 7.5
    final t = v.trim().replaceAll(',', '.');
    final slash = RegExp(r'^(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)$').firstMatch(t);
    if (slash != null) {
      return (double.parse(slash[1]!) + double.parse(slash[2]!)) / 2;
    }
    final pm = RegExp(r'^(\d+(?:\.\d+)?)([+-])$').firstMatch(t);
    if (pm != null) return double.parse(pm[1]!) + (pm[2] == '+' ? 0.25 : -0.25);
    return double.tryParse(t);
  }
  return null;
}

/// Subjects with their grades (all_subjects overview + subject_detail).
List<SubjectGrades> parseSubjects(
  Map<String, dynamic> overview,
  Map<String, Map<String, dynamic>> details,
) {
  final result = <SubjectGrades>[];
  for (final row in _l(overview['subjects'])) {
    final subject = _m(row['subject']);
    final id = _s(row['subjectId'] ?? subject['id']);
    final name = _s(subject['name']).isNotEmpty ? _s(subject['name']) : id;
    final detail = details[id] ?? {};
    final source = _l(detail['grades']).isNotEmpty ? _l(detail['grades']) : _l(row['grades']);
    final grades = source
        .where((g) => !_truthy(g['deleted']) && !_truthy(g['cancelled']))
        .map(parseGrade)
        .toList()
      ..sort((a, b) => (b.date ?? DateTime(1970)).compareTo(a.date ?? DateTime(1970)));
    final observations = _l(detail['observations'])
        .where((o) => !_truthy(o['cancelled']) && !_truthy(o['hidden']))
        .map((o) => Observation(
              id: _s(o['id']),
              date: parseDate(o['date']),
              type: _s(o['typeName']),
              note: _s(o['note']),
            ))
        .toList()
      ..sort((a, b) => (b.date ?? DateTime(1970)).compareTo(a.date ?? DateTime(1970)));
    // Observed: 0 means "no average", not a grade of 0.
    double? avg(dynamic v) {
      final n = _num(v);
      return n == null || n == 0 ? null : n;
    }

    result.add(SubjectGrades(
      id: id,
      name: name,
      grades: grades,
      observations: observations,
      averageSemester: avg(row['averageSemester'] ?? detail['averageSemester']),
      averageYear: avg(row['averageYear'] ?? detail['averageYear']),
    ));
  }
  result.sort((a, b) => a.name.compareTo(b.name));
  return result;
}

/// One grade from subject_detail.grades[] or getGrade. Point ratings have
/// grade: null and their points in competences[].grade ("5.00", scale 6).
Grade parseGrade(Map<String, dynamic> g) {
  final raw = g['grade'] ?? g['value'] ?? g['displayValue'];
  return Grade(
    id: _s(g['id']),
    date: parseDate(g['date'] ?? g['createdAt']),
    display: _s(raw),
    value: _num(raw),
    weight: (_num(g['weight']) ?? 100) / 100,
    type: _s(g['typeName'] ?? g['type']),
    title: _s(g['name']),
    description: _s(g['description']),
    competences: _l(g['competences'])
        .map((c) => Competence(
              name: _s(c['typeName'] ?? c['name']),
              points: _num(c['grade']),
              description: _s(c['description'] ?? c['note']),
            ))
        .toList(),
  );
}

Absences parseAbsences(Map<String, dynamic> raw) {
  final stats = _m(raw['statistics']);
  int? i(dynamic v) => v == null ? null : int.tryParse(_s(v));
  List<AbsenceDay> days(dynamic list) => _l(list).map((d) {
        final group = _l(d['group']);
        return AbsenceDay(
          date: parseDate(d['date']),
          lessons: group.length,
          minutes: group.fold(0, (sum, h) => sum + (i(h['minutes']) ?? 0)),
          justified: i(d['justified']),
          note: _s(d['note']),
        );
      }).toList()
        ..sort((a, b) => (b.date ?? DateTime(1970)).compareTo(a.date ?? DateTime(1970)));
  return Absences(
    count: i(stats['counter']),
    notJustified: i(stats['notJustified']),
    delayed: i(stats['delayed']),
    percentage: _num(stats['percentage']),
    days: days(raw['absences']),
    future: days(raw['futureAbsences']),
  );
}

/// Child name from a parent profile name "Eltern-Account 1 Nachname Vorname".
/// Parents have one login per child; the family name comes first.
String childNameFromProfile(Map<String, dynamic> profile) {
  final parts = _s(profile['name']).trim().split(RegExp(r'\s+'));
  if (parts.length >= 3 && parts[0].toLowerCase().startsWith('eltern') && int.tryParse(parts[1]) != null) {
    final rest = parts.sublist(2);
    return rest.length > 1 ? rest.sublist(1).join(' ') : rest.first;
  }
  return '';
}

/// Subject IDs worth a subject_detail request (avoids needless traffic).
List<String> subjectsWithDetails(Map<String, dynamic> overview) => [
      for (final row in _l(overview['subjects']))
        if (_l(row['grades']).isNotEmpty ||
            (int.tryParse(_s(row['countObservations'])) ?? 0) > 0 ||
            (int.tryParse(_s(row['countCompetences'])) ?? 0) > 0 ||
            (int.tryParse(_s(row['countDescriptions'])) ?? 0) > 0)
          _s(row['subjectId'] ?? _m(row['subject'])['id'])
    ]..removeWhere((id) => id.isEmpty);

List<AppNotification> parseNotifications(List<Map<String, dynamic>> raw) => raw
    .map((n) => AppNotification(
          id: _s(n['id']),
          objectId: _s(n['objectId']),
          title: _s(n['title']),
          subtitle: _s(n['subTitle'] ?? n['subtitle']),
          type: _s(n['type']),
          sent: parseDate(n['timeSent']),
        ))
    .toList();
