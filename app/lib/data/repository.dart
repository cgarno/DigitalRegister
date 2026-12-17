import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../api/dr_api.dart';
import 'credentials.dart';
import '../api/parsers.dart';
import '../models.dart';
import 'demo_data.dart';

/// Raw responses for one child. Kept raw so the offline cache and the demo
/// mode run through exactly the same parsers as live data.
typedef RawBundle = Map<String, dynamic>;

ChildData parseBundle(RawBundle raw) {
  List<Map<String, dynamic>> list(String k) => raw[k] is List
      ? (raw[k] as List).whereType<Map>().map((e) => e.cast<String, dynamic>()).toList()
      : [];
  Map<String, dynamic> map(String k) =>
      raw[k] is Map ? (raw[k] as Map).cast<String, dynamic>() : {};
  final details = map('subjectDetails').map(
      (k, v) => MapEntry(k, v is Map ? v.cast<String, dynamic>() : <String, dynamic>{}));
  return ChildData(
    tasks: dashboardTasks(list('dashboard')),
    lessons: extractLessons(raw['calendar'] is List ? raw['calendar'] as List : const []),
    messages: parseMessages(list('messages')),
    subjects: parseSubjects(map('subjects'), details),
    notifications: parseNotifications(list('notifications')),
    absences: parseAbsences(map('absences')),
    fetchedAt: DateTime.tryParse('${raw['fetchedAt']}') ?? DateTime.now(),
  );
}

abstract class RegisterSource {
  /// Checks the login and fills in child name and student ID where possible.
  Future<Account> identify(Account account);
  Future<RawBundle> fetch(Account account);
  Future<bool> markMessageRead(String messageId);
  void close() {}
}

class LiveSource implements RegisterSource {
  LiveSource(this.api);
  factory LiveSource.forAccount(Account a) =>
      LiveSource(DrApi(baseUrl: a.baseUrl, username: a.username, password: a.password));
  final DrApi api;

  @override
  Future<Account> identify(Account account) async {
    await api.login();
    var name = account.childName;
    var studentId = account.studentId;
    if (name.isEmpty) {
      try {
        name = childNameFromProfile(await api.profile());
      } on DrAuthException {
        rethrow;
      } catch (_) {}
    }
    if (studentId.isEmpty) {
      try {
        final kids = extractChildren(await api.config());
        if (kids.length == 1) {
          studentId = kids.first.id;
          if (name.isEmpty) name = kids.first.firstName;
        }
      } on DrAuthException {
        rethrow;
      } catch (_) {
        // getConfig is not confirmed. Without an ID, grades stay empty and
        // the user can enter the ID in the settings.
      }
    }
    return account.copyWith(childName: name, studentId: studentId);
  }

  @override
  Future<RawBundle> fetch(Account account) async {
    final today = DateTime.now();
    final start = DateTime(today.year, today.month, today.day);
    final dashboard = await api.dashboard();
    final calendar = [
      await api.calendar(start),
      await api.calendar(start.add(const Duration(days: 7))),
    ];
    Future<T> optional<T>(Future<T> f, T fallback) async {
      try {
        return await f;
      } on DrAuthException {
        rethrow;
      } catch (_) {
        return fallback;
      }
    }

    final absences = await optional(api.absences(), <String, dynamic>{});
    final messages = await optional(api.messages(), <Map<String, dynamic>>[]);
    final notifications = await optional(api.unreadNotifications(), <Map<String, dynamic>>[]);
    var subjects = <String, dynamic>{};
    final details = <String, dynamic>{};
    final sid = account.studentId;
    if (sid.isNotEmpty) {
      subjects = await optional(api.subjects(sid), <String, dynamic>{});
      final ids = subjectsWithDetails(subjects);
      // At most 4 requests at a time, like the HA integration.
      for (var i = 0; i < ids.length; i += 4) {
        final chunk = ids.skip(i).take(4).toList();
        final results = await Future.wait(chunk.map(
            (id) => optional(api.subjectDetail(sid, int.tryParse(id) ?? id), <String, dynamic>{})));
        for (var j = 0; j < chunk.length; j++) {
          details[chunk[j]] = results[j];
        }
      }
    }
    return {
      'dashboard': dashboard,
      'calendar': calendar,
      'absences': absences,
      'messages': messages,
      'notifications': notifications,
      'subjects': subjects,
      'subjectDetails': details,
      'fetchedAt': DateTime.now().toIso8601String(),
    };
  }

  @override
  Future<bool> markMessageRead(String messageId) =>
      api.markMessageRead(int.tryParse(messageId) ?? messageId);

  @override
  void close() => api.close();
}

class DemoSource implements RegisterSource {
  @override
  Future<Account> identify(Account account) async => account;
  @override
  Future<RawBundle> fetch(Account account) async {
    await Future<void>.delayed(const Duration(milliseconds: 300));
    return demoBundle(account.studentId);
  }

  @override
  Future<bool> markMessageRead(String messageId) async => true;
  @override
  void close() {}
}

/// Last successful data per child, for offline use and fast app start.
class BundleCache {
  static String _key(String account, String childId) => 'bundle|$account|$childId';

  static Future<void> save(String account, String childId, RawBundle raw) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_key(account, childId), jsonEncode(raw));
  }

  static Future<RawBundle?> load(String account, String childId) async {
    final prefs = await SharedPreferences.getInstance();
    final s = prefs.getString(_key(account, childId));
    if (s == null) return null;
    try {
      return (jsonDecode(s) as Map).cast<String, dynamic>();
    } catch (_) {
      return null;
    }
  }

  static Future<void> clear() async {
    final prefs = await SharedPreferences.getInstance();
    for (final k in prefs.getKeys().where((k) => k.startsWith('bundle|')).toList()) {
      await prefs.remove(k);
    }
  }
}
