// Background check for new register notifications and messages.
//
// Android: WorkManager runs this about every 30 minutes (minimum 15), when
// the system allows it. iOS: not registered yet. iOS only grants rare,
// unpredictable background time, so reliable iOS alerts need a push server
// (see README, "Push auf iOS").
import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import 'api/dr_api.dart';
import 'api/parsers.dart';
import 'data/credentials.dart';

const _taskName = 'register-check';
final _notifications = FlutterLocalNotificationsPlugin();

bool get backgroundSupported =>
    !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

Future<void> initNotifications() async {
  if (kIsWeb) return;
  await _notifications.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      iOS: DarwinInitializationSettings(),
    ),
  );
}

Future<void> enableBackgroundChecks(bool enabled) async {
  if (!backgroundSupported) return;
  final prefs = await SharedPreferences.getInstance();
  await prefs.setBool('backgroundChecks', enabled);
  await Workmanager().initialize(callbackDispatcher);
  if (enabled) {
    await _notifications
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()
        ?.requestNotificationsPermission();
    await Workmanager().registerPeriodicTask(
      _taskName,
      _taskName,
      frequency: const Duration(minutes: 30),
      constraints: Constraints(networkType: NetworkType.connected),
      existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
    );
  } else {
    await Workmanager().cancelByUniqueName(_taskName);
  }
}

@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, input) async {
    WidgetsFlutterBinding.ensureInitialized();
    try {
      await checkForNews();
    } catch (_) {
      // Network or login problems: try again next run.
    }
    return true;
  });
}

/// Fetches unread notifications and messages for every child's login and
/// alerts once per new ID. The first run per login only records what exists,
/// so installing the app does not produce a flood of old alerts.
Future<int> checkForNews() async {
  var total = 0;
  for (final a in await AccountStore.load()) {
    if (a.isDemo) continue;
    try {
      total += await _checkAccount(a);
    } catch (_) {
      // One failing login must not block the other children.
    }
  }
  return total;
}

Future<int> _checkAccount(Account a) async {
  final prefs = await SharedPreferences.getInstance();
  final api = DrApi(baseUrl: a.baseUrl, username: a.username, password: a.password);
  final who = a.childName.isNotEmpty ? '${a.childName}: ' : '';
  try {
    final notes = parseNotifications(await api.unreadNotifications());
    final messages = parseMessages(await api.messages()).where((m) => m.unread);
    final key = 'seen|${a.key}';
    final firstRun = !prefs.containsKey(key);
    final seen = (prefs.getStringList(key) ?? []).toSet();
    final alerts = <(String, String, String)>[];
    for (final n in notes) {
      if (seen.contains('n${n.id}')) continue;
      var body = n.subtitle;
      // Point ratings: the notification has no value, getGrade has the points.
      if (!firstRun && n.type == 'grade' && n.objectId.isNotEmpty) {
        try {
          final g = parseGrade(await api.grade(int.tryParse(n.objectId) ?? n.objectId));
          if (g.badge != '?') body = [g.badge, body].where((e) => e.isNotEmpty).join(' · ');
        } catch (_) {}
      }
      alerts.add(('n${n.id}', '$who${n.title}', body));
    }
    for (final m in messages) {
      if (!seen.contains('m${m.id}')) alerts.add(('m${m.id}', '${who}Mitteilung: ${m.subject}', m.sender));
    }
    if (!firstRun) {
      await initNotifications();
      for (final (id, title, body) in alerts) {
        await _notifications.show(
          id: '${a.key}$id'.hashCode & 0x7fffffff,
          title: title,
          body: body,
          notificationDetails: const NotificationDetails(
            android: AndroidNotificationDetails('register', 'Digitales Register',
                channelDescription: 'Neue Bewertungen, Mitteilungen und Hinweise',
                importance: Importance.high, priority: Priority.high),
            iOS: DarwinNotificationDetails(),
          ),
        );
      }
    }
    seen.addAll(alerts.map((x) => x.$1));
    final list = seen.toList();
    await prefs.setStringList(key, list.length > 500 ? list.sublist(list.length - 500) : list);
    return firstRun ? 0 : alerts.length;
  } finally {
    api.close();
  }
}
