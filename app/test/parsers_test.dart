import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:klassenbuch/api/dr_api.dart';
import 'package:klassenbuch/api/parsers.dart';
import 'package:klassenbuch/data/demo_data.dart';
import 'package:klassenbuch/data/repository.dart';

void main() {
  test('normaliseBaseUrl', () {
    expect(normaliseBaseUrl('meineschule'), 'https://meineschule.digitalesregister.it/v2');
    expect(normaliseBaseUrl('meineschule.digitalesregister.it'), 'https://meineschule.digitalesregister.it/v2');
    expect(normaliseBaseUrl('https://meineschule.digitalesregister.it/v2/#student/dashboard'),
        'https://meineschule.digitalesregister.it/v2');
  });

  test('extractChildren finds parent children and student accounts', () {
    final parent = extractChildren({
      'user': {
        'children': [
          {'id': 5, 'firstName': 'Lea', 'lastName': 'X'},
          {'id': 6, 'firstName': 'Tim', 'lastName': 'X'},
        ]
      }
    });
    expect(parent.map((c) => c.id), ['5', '6']);
    final student = extractChildren({'role': 'student', 'userId': 9, 'fullName': 'Max Muster'});
    expect(student.single.firstName, 'Max');
  });

  test('quillToText', () {
    expect(quillToText('{"ops":[{"insert":"Hallo\\n"},{"insert":{"image":"x"}}]}'), 'Hallo\n[Anhang]');
    expect(quillToText('plain'), 'plain');
  });

  test('demo bundle parses through the real parsers', () {
    final data = parseBundle(demoBundle('101'));
    expect(data.tasks.where((t) => t.isExam), isNotEmpty);
    expect(data.messages.first.unread, isTrue);
    expect(data.subjects.first.average, isNotNull);
    expect(data.lessons.any((l) => l.cancelled), isTrue);
    expect(data.lessons.first.room, isNotEmpty);
  });

  test('grade averages are weighted, with +, - and / grades', () {
    final s = parseSubjects({
      'subjects': [
        {
          'subjectId': 1,
          'subject': {'name': 'Mathe'},
          'grades': [
            {'grade': '8', 'weight': 100},
            {'grade': '6+', 'weight': 50},
            {'grade': '7/8', 'weight': 100},
          ]
        }
      ]
    }, {}).single;
    // (8*1 + 6.25*0.5 + 7.5*1) / 2.5
    expect(s.average, closeTo(7.45, 0.001));
  });

  test('api keeps the session cookie and logs in again when the session ended', () async {
    var logins = 0, dashboardCalls = 0;
    final client = MockClient((req) async {
      if (req.url.path.endsWith('/api/auth/login')) {
        logins++;
        return http.Response(jsonEncode({'loggedIn': true}), 200,
            headers: {'set-cookie': 'PHPSESSID=s$logins; path=/; HttpOnly'});
      }
      expect(req.headers['cookie'], 'PHPSESSID=s$logins');
      dashboardCalls++;
      if (dashboardCalls == 1) return http.Response(jsonEncode({'noSession': true}), 200);
      return http.Response(jsonEncode([{'date': '2026-11-20', 'items': []}]), 200);
    });
    final api = DrApi(baseUrl: 'https://x.digitalesregister.it/v2', username: 'u', password: 'p', client: client);
    final d = await api.dashboard();
    expect(d, hasLength(1));
    expect(logins, 2);
  });

  test('wrong password raises DrAuthException', () async {
    final client = MockClient((req) async =>
        http.Response(jsonEncode({'loggedIn': false, 'error': 'Falsches Passwort'}), 200));
    final api = DrApi(baseUrl: 'https://x/v2', username: 'u', password: 'p', client: client);
    expect(api.login(), throwsA(isA<DrAuthException>()));
  });

  test('point ratings: grade null, points in competences (observed 20.11.2026)', () {
    final g = parseGrade({
      'id': 4001, 'grade': null, 'weight': 100, 'typeName': 'anderes', 'name': 'Weitsprung',
      'description': '', 'date': '2026-11-11',
      'competences': [
        {'typeName': 'Sportmotorische Grundqualifikationen: Bewegungsabläufe', 'description': 'x', 'grade': '5.00'}
      ],
    });
    expect(g.isPoints, isTrue);
    expect(g.badge, '5/6');
    expect(g.value, isNull);
    expect(g.competences.single.pointsText, '5/6');
    expect(g.title, 'Weitsprung');
  });

  test('absences statistics (observed response)', () {
    final a = parseAbsences({
      'absences': [
        {
          'date': '2026-10-01',
          'group': [{'id': 5001, 'minutes': 55, 'wholeLessonAbsence': 1}],
          'justified': 2,
          'note': ''
        }
      ],
      'futureAbsences': [],
      'statistics': {'counter': 2, 'percentage': '0.8', 'justified': 2, 'notJustified': 0, 'delayed': 0},
    });
    expect(a.count, 2);
    expect(a.percentage, 0.8);
    expect(a.notJustified, 0);
    expect(a.days.single.isJustified, isTrue);
    expect(a.days.single.minutes, 55);
  });

  test('child name from parent profile', () {
    expect(childNameFromProfile({'name': 'Eltern-Account 1 Muster Lea Marie'}), 'Lea Marie');
    expect(childNameFromProfile({'name': 'Max Muster'}), '');
  });

  test('homework in observed dashboard shape', () {
    final t = dashboardTasks([
      {
        'date': '2026-09-29',
        'items': [
          {'id': 127, 'type': 'gradeGroup', 'title': 'Hausaufgabe', 'subtitle': 'Seite 12 lesen', 'label': 'GU',
            'homework': 1, 'checked': false, 'deadline': '2026-10-01 08:45:00'},
          {'id': 2001, 'type': 'grade', 'title': 'Bewertung', 'grade': null, 'label': 'ITA'},
        ]
      }
    ]).single;
    expect(t.title, 'Seite 12 lesen');
    expect(t.subject, 'GU');
    expect(t.date, DateTime(2026, 10, 1, 8, 45));
    expect(t.isExam, isFalse);
  });

  test('averages of 0 mean "none"', () {
    final s = parseSubjects({
      'subjects': [
        {'subjectId': 2, 'subject': {'id': 2, 'name': 'ITA'}, 'grades': [], 'averageSemester': 0}
      ]
    }, {}).single;
    expect(s.average, isNull);
  });

  test('markAsRead checks success', () async {
    final client = MockClient((req) async {
      if (req.url.path.endsWith('/login')) {
        return http.Response(jsonEncode({'loggedIn': true}), 200, headers: {'set-cookie': 'S=1; path=/'});
      }
      expect(jsonDecode(req.body), {'messageId': 123});
      return http.Response(jsonEncode({'success': true, 'timeReadTimeStamp': '2026-11-20 09:19:32'}), 200);
    });
    final api = DrApi(baseUrl: 'https://x/v2', username: 'u', password: 'p', client: client);
    expect(await api.markMessageRead(123), isTrue);
  });
}
