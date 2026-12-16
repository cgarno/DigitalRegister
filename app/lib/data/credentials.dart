import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// One register login. Parents get one login per child ("Eltern-Account 1",
/// "Eltern-Account 2", ...), so one account in the app = one child.
/// Stored in the iOS Keychain / Android Keystore; the password only ever goes
/// to the school's own register server.
class Account {
  const Account({
    required this.baseUrl,
    required this.username,
    required this.password,
    this.studentId = '',
    this.childName = '',
  });
  final String baseUrl;
  final String username;
  final String password;

  /// Internal student ID, needed for grades and observations (all_subjects).
  final String studentId;
  final String childName;

  bool get isDemo => username.startsWith(demoPrefix);
  String get key => '$baseUrl|$username'.toLowerCase();
  String get displayName => childName.isNotEmpty ? childName : username;

  Account copyWith({String? password, String? studentId, String? childName}) => Account(
        baseUrl: baseUrl,
        username: username,
        password: password ?? this.password,
        studentId: studentId ?? this.studentId,
        childName: childName ?? this.childName,
      );

  Map<String, String> toJson() => {
        'baseUrl': baseUrl,
        'username': username,
        'password': password,
        'studentId': studentId,
        'childName': childName,
      };

  factory Account.fromJson(Map<String, dynamic> j) => Account(
        baseUrl: '${j['baseUrl'] ?? ''}',
        username: '${j['username'] ?? ''}',
        password: '${j['password'] ?? ''}',
        studentId: '${j['studentId'] ?? ''}',
        childName: '${j['childName'] ?? ''}',
      );

  static const demoPrefix = '__demo__';
}

class AccountStore {
  static const _storage = FlutterSecureStorage();
  static const _key = 'accounts';

  static Future<List<Account>> load() async {
    final raw = await _storage.read(key: _key);
    if (raw == null || raw.isEmpty) return [];
    try {
      return (jsonDecode(raw) as List)
          .whereType<Map>()
          .map((e) => Account.fromJson(e.cast<String, dynamic>()))
          .toList();
    } catch (_) {
      return [];
    }
  }

  static Future<void> save(List<Account> accounts) =>
      _storage.write(key: _key, value: jsonEncode(accounts.map((a) => a.toJson()).toList()));

  static Future<void> clear() => _storage.deleteAll();
}
