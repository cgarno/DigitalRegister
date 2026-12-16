// Invented sample data in the register's response format. Used for the demo
// mode (store review, screenshots, trying the app without an account).
import 'credentials.dart';

const demoAccounts = [
  Account(baseUrl: 'demo', username: '${Account.demoPrefix}anna', password: '', studentId: '101', childName: 'Anna'),
  Account(baseUrl: 'demo', username: '${Account.demoPrefix}paul', password: '', studentId: '102', childName: 'Paul'),
];

String _d(int offset) {
  final n = DateTime.now().add(Duration(days: offset));
  return '${n.year.toString().padLeft(4, '0')}-${n.month.toString().padLeft(2, '0')}-${n.day.toString().padLeft(2, '0')}';
}

/// A past school day about n days ago (weekends move back to Friday).
String _past(int n) {
  var d = DateTime.now().subtract(Duration(days: n));
  while (d.weekday > 5) {
    d = d.subtract(const Duration(days: 1));
  }
  return _d(d.difference(DateTime.now()).inDays);
}

/// Date of the n-th school day (Mon to Fri) from today, as offset in days.
int _school(int n) {
  var offset = 0, found = 0;
  while (true) {
    offset++;
    if (DateTime.now().add(Duration(days: offset)).weekday <= 5 && ++found == n) return offset;
  }
}

Map<String, dynamic> demoBundle(String childId) {
  final anna = childId != '102';
  final subjects = anna
      ? ['Mathematik', 'Deutsch', 'Italienisch', 'Englisch', 'Naturkunde', 'Geschichte']
      : ['Mathematik', 'Deutsch', 'Italienisch', 'Musik', 'Sport', 'Kunst'];
  final grades = anna
      ? [
          ['8', '7+', '9'],
          ['7', '7/8'],
          ['6+', '7-', '7'],
          ['9', '8+'],
          ['8'],
          ['7', '8-'],
        ]
      : [
          ['7', '6+'],
          ['8', '8'],
          ['7-'],
          ['9'],
          ['10', '9'],
          ['8+'],
        ];
  final rows = <Map<String, dynamic>>[];
  final details = <String, dynamic>{};
  for (var i = 0; i < subjects.length; i++) {
    final id = '${i + 1}';
    final list = <Map<String, dynamic>>[
      for (var j = 0; j < grades[i].length; j++)
        {
          'id': i * 10 + j,
          'date': _d(-3 - j * 11 - i),
          'grade': grades[i][j],
          'weight': j == 0 && i.isEven ? 50 : 100,
          'typeName': j.isEven ? 'Schularbeit' : 'Mündliche Prüfung',
          'name': j.isEven ? 'Kapitel ${3 - j}' : '',
        }
    ];
    // Point ratings like in the register: grade null, points in competences.
    if (subjects[i] == 'Sport' || subjects[i] == 'Naturkunde' || subjects[i] == 'Musik') {
      list.add({
        'id': 900 + i,
        'date': _d(-2 - i),
        'grade': null,
        'weight': 100,
        'typeName': 'anderes',
        'name': subjects[i] == 'Sport' ? 'Weitsprung' : (subjects[i] == 'Musik' ? 'Rhythmus' : 'Versuch Wasserkreislauf'),
        'competences': [
          {
            'typeName': subjects[i] == 'Sport' ? 'Sportmotorische Grundqualifikationen' : 'Fachwissen anwenden',
            'description': 'Kann das Gelernte selbstständig anwenden.',
            'grade': i.isEven ? '5.00' : '4.00',
          }
        ],
      });
    }
    rows.add({
      'subjectId': id,
      'subject': {'id': id, 'name': subjects[i]},
      'grades': list,
      'averageSemester': 0,
    });
    details[id] = {
      'grades': list,
      'observations': [
        if (i == 1)
          {'id': 700 + i, 'date': _d(-4), 'typeName': 'Sehr gute Mitarbeit', 'note': '', 'cancelled': 0, 'hidden': 0},
        if (i == 3)
          {'id': 710 + i, 'date': _d(-9), 'typeName': 'Hausaufgabe vergessen', 'note': 'Arbeitsblatt fehlte', 'cancelled': 0, 'hidden': 0},
      ],
    };
  }

  Map<String, dynamic> lesson(int day, int hour, String subject,
          {bool cancelled = false, bool substitute = false, String teacher = 'Maria Muster'}) =>
      {
        'isLesson': 1,
        'lesson': {
          'id': day * 10 + hour,
          'date': _d(day),
          'hour': hour,
          'timeStartObject': {'text': ['07:45', '08:35', '09:25', '10:25', '11:15', '12:05'][hour - 1]},
          'timeEndObject': {'text': ['08:35', '09:25', '10:15', '11:15', '12:05', '12:55'][hour - 1]},
          'subject': {'id': subject.hashCode, 'name': subject},
          'teachers': [
            {'firstName': teacher.split(' ').first, 'lastName': teacher.split(' ').last}
          ],
          'rooms': [
            {'name': '${anna ? 2 : 1}${String.fromCharCode(65 + hour % 3)}'}
          ],
          'isSubstitute': substitute ? 1 : 0,
          'cancelled': cancelled ? 1 : 0,
        }
      };

  final calendar = <dynamic>[
    {
      'days': [
        for (var day = 0; day < 7; day++)
          if (DateTime.now().add(Duration(days: day)).weekday <= 5)
            [
              for (var h = 1; h <= 6; h++)
                lesson(day, h, subjects[(h + day) % subjects.length],
                    cancelled: day == _school(1) && h == 5,
                    substitute: day == 0 && h == 3,
                    teacher: day == 0 && h == 3 ? 'Thomas Vertretung' : 'Maria Muster')
            ]
      ]
    }
  ];

  return {
    'dashboard': [
      {
        'date': _d(_school(1)),
        'items': [
          {
            'id': 9001,
            'type': 'gradeGroup',
            'homework': 1,
            'title': 'Hausaufgabe',
            'subtitle': anna ? 'Buch S. 54, Nr. 3 bis 7' : 'Lied auswendig lernen',
            'label': anna ? 'MAT' : 'MUS',
            'deadline': '${_d(_school(1))} 07:45:00',
          },
        ]
      },
      {
        'date': _d(_school(3)),
        'items': [
          {
            'id': 9002,
            'type': 'gradeGroup',
            'homework': 0,
            'title': 'Schularbeit',
            'subtitle': anna ? 'Unit 4' : 'Brüche',
            'label': anna ? 'ENG' : 'MAT',
          },
          {
            'id': 9003,
            'type': 'gradeGroup',
            'homework': 1,
            'title': 'Hausaufgabe',
            'subtitle': 'Aufsatz fertig schreiben',
            'label': 'DEU',
            'deadline': '${_d(_school(3))} 07:45:00',
          },
        ]
      },
    ],
    'calendar': calendar,
    'absences': {
      'absences': [
        {
          'date': _past(12),
          'group': [
            {'id': 1, 'minutes': 55, 'wholeLessonAbsence': 1},
            {'id': 2, 'minutes': 50, 'wholeLessonAbsence': 1},
          ],
          'justified': 2,
          'note': '',
        },
        if (anna)
          {
            'date': _past(30),
            'group': [
              {'id': 3, 'minutes': 55, 'wholeLessonAbsence': 1}
            ],
            'justified': 2,
            'note': 'Arzttermin',
          },
      ],
      'futureAbsences': [],
      'statistics': {
        'counter': anna ? 3 : 2,
        'percentage': anna ? '1.5' : '1.0',
        'justified': anna ? 3 : 2,
        'notJustified': 0,
        'delayed': anna ? 1 : 0,
      },
    },
    'messages': [
      {
        'id': 501,
        'subject': 'Elternsprechtag am Donnerstag',
        'fromName': 'Direktion',
        'timeSent': '${_d(-1)} 10:12:00',
        'timeRead': null,
        'text': '{"ops":[{"insert":"Liebe Eltern,\\nder Elternsprechtag findet am Donnerstag von 14 bis 18 Uhr statt. Bitte reservieren Sie Ihre Termine im Register.\\n"}]}',
        'submissions': [
          {'originalName': 'Terminliste.pdf'}
        ],
      },
      {
        'id': 502,
        'subject': 'Lehrausgang ins Naturmuseum',
        'fromName': 'Maria Muster',
        'timeSent': '${_d(-6)} 08:30:00',
        'timeRead': '${_d(-6)} 19:02:00',
        'text': '{"ops":[{"insert":"Am Freitag besuchen wir das Naturmuseum. Treffpunkt 8:00 Uhr vor der Schule.\\n"}]}',
      },
    ],
    'notifications': [
      {
        'id': 77,
        'type': 'grade',
        'title': 'Neue Bewertung',
        'subTitle': '${subjects.first}: ${grades.first.first}',
        'timeSent': '${_d(-3)} 12:00:00',
      }
    ],
    'subjects': {'subjects': rows},
    'subjectDetails': details,
    'fetchedAt': DateTime.now().toIso8601String(),
  };
}
