// Client for the (undocumented) web API of the Digitales Register.
//
// Ported from the Home Assistant integration (api.py). The register keeps the
// login in a session cookie, so the client stores cookies itself and sends
// them back on every request. If the session expired, it logs in again once.
import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

class DrException implements Exception {
  DrException(this.message);
  final String message;
  @override
  String toString() => message;
}

class DrAuthException extends DrException {
  DrAuthException(super.message);
}

class DrHttpException extends DrException {
  DrHttpException(this.statusCode, String path)
      : super('HTTP $statusCode bei $path');
  final int statusCode;
}

/// Normalises what the user typed ("meineschule", "meineschule.digitalesregister.it",
/// a full URL with /v2/...) into the API base URL.
String normaliseBaseUrl(String input) {
  var value = input.trim();
  if (value.isEmpty) return value;
  if (!value.contains('.')) value = '$value.digitalesregister.it';
  if (!value.startsWith('http')) value = 'https://$value';
  final uri = Uri.parse(value);
  return 'https://${uri.host}/v2';
}

class DrApi {
  DrApi({
    required String baseUrl,
    required this.username,
    required this.password,
    http.Client? client,
  })  : baseUrl = baseUrl.endsWith('/')
            ? baseUrl.substring(0, baseUrl.length - 1)
            : baseUrl,
        _client = client ?? http.Client();

  final String baseUrl;
  final String username;
  final String password;
  final http.Client _client;

  final Map<String, String> _cookies = {};
  bool _loggedIn = false;
  Completer<void>? _loginInProgress;
  int _loginGeneration = 0;

  bool get isLoggedIn => _loggedIn;

  void _storeCookies(http.BaseResponse response) {
    final header = response.headers['set-cookie'];
    if (header == null || header.isEmpty) return;
    // package:http joins several Set-Cookie headers with commas. Split only on
    // commas that start a new "name=value" pair (expires dates contain commas).
    for (final raw in header.split(RegExp(r',(?=\s*[A-Za-z0-9_\-]+=)'))) {
      final parts = raw.split(';');
      final pair = parts.first.trim();
      final eq = pair.indexOf('=');
      if (eq <= 0) continue;
      final name = pair.substring(0, eq).trim();
      final value = pair.substring(eq + 1).trim();
      final attrs = parts.skip(1).map((p) => p.trim().toLowerCase()).toList();
      final deleted = value.toLowerCase() == 'deleted' ||
          attrs.contains('max-age=0') ||
          attrs.any((a) => a.startsWith('expires=') && a.contains('1970'));
      if (deleted) {
        _cookies.remove(name);
      } else {
        _cookies[name] = value;
      }
    }
  }

  Map<String, String> _headers() => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (_cookies.isNotEmpty)
          'Cookie': _cookies.entries.map((e) => '${e.key}=${e.value}').join('; '),
      };

  dynamic _decode(http.Response response) {
    final body = utf8.decode(response.bodyBytes);
    if (body.isEmpty) return null;
    try {
      return jsonDecode(body);
    } on FormatException {
      return body; // e.g. an HTML redirect page when logged out
    }
  }

  Future<void> login() async {
    _cookies.clear();
    final response = await _client.post(
      Uri.parse('$baseUrl/api/auth/login'),
      headers: _headers(),
      body: jsonEncode({'username': username, 'password': password}),
    );
    _storeCookies(response);
    if (response.statusCode >= 400) {
      throw DrHttpException(response.statusCode, '/api/auth/login');
    }
    final data = _decode(response);
    if (data is! Map || data['loggedIn'] != true) {
      final error = data is Map ? data['error'] : null;
      throw DrAuthException('${error ?? 'Login fehlgeschlagen'}');
    }
    if (_cookies.isEmpty) {
      throw DrAuthException('Login erfolgreich, aber kein Session-Cookie erhalten');
    }
    _loggedIn = true;
    _loginGeneration++;
  }

  /// Logs in unless another request already did so since [generation].
  Future<void> _relogin(int generation) async {
    if (_loginInProgress != null) return _loginInProgress!.future;
    if (_loggedIn && _loginGeneration != generation) return;
    final completer = Completer<void>();
    _loginInProgress = completer;
    _loggedIn = false;
    try {
      await login();
      completer.complete();
    } catch (e, st) {
      completer.completeError(e, st);
      rethrow;
    } finally {
      _loginInProgress = null;
    }
  }

  static bool looksLoggedOut(dynamic data) {
    if (data is Map) {
      return data['noSession'] == true || data['forceLogout'] == true;
    }
    if (data is String) {
      final v = data.toLowerCase();
      return v.contains('/v2/login') && v.contains('window.location');
    }
    return false;
  }

  Future<dynamic> _once(String method, String path, Map<String, dynamic>? payload) async {
    final uri = Uri.parse('$baseUrl$path');
    final response = method == 'POST'
        ? await _client.post(uri, headers: _headers(), body: jsonEncode(payload ?? {}))
        : await _client.get(uri, headers: _headers());
    _storeCookies(response);
    if (response.statusCode >= 400) throw DrHttpException(response.statusCode, path);
    return _decode(response);
  }

  Future<dynamic> _request(String method, String path, [Map<String, dynamic>? payload]) async {
    if (!_loggedIn) await _relogin(_loginGeneration);
    final generation = _loginGeneration;
    dynamic data;
    try {
      data = await _once(method, path, payload);
    } on DrHttpException catch (e) {
      if (e.statusCode != 401 && e.statusCode != 403) rethrow;
      await _relogin(generation);
      data = await _once(method, path, payload);
    }
    if (looksLoggedOut(data)) {
      await _relogin(generation);
      data = await _once(method, path, payload);
    }
    return data;
  }

  Future<dynamic> post(String path, [Map<String, dynamic>? payload]) =>
      _request('POST', path, payload);
  Future<dynamic> get(String path) => _request('GET', path);

  static List<Map<String, dynamic>> _list(dynamic d) =>
      d is List ? d.whereType<Map>().map((e) => e.cast<String, dynamic>()).toList() : [];
  static Map<String, dynamic> _map(dynamic d) =>
      d is Map ? d.cast<String, dynamic>() : <String, dynamic>{};

  Future<List<Map<String, dynamic>>> dashboard() async =>
      _list(await post('/api/student/dashboard/dashboard', {'viewFuture': true}));

  Future<Map<String, dynamic>> calendar(DateTime startDate) async => _map(await post(
      '/api/calendar/student', {'startDate': startDate.toIso8601String().substring(0, 10)}));

  Future<Map<String, dynamic>> absences() async =>
      _map(await post('/api/student/dashboard/absences'));

  Future<List<Map<String, dynamic>>> messages() async =>
      _list(await post('/api/message/getMyMessages'));

  Future<List<Map<String, dynamic>>> unreadNotifications() async =>
      _list(await post('/api/notification/unread'));

  Future<Map<String, dynamic>> subjects(String studentId) async =>
      _map(await post('/api/student/all_subjects', {'studentId': studentId}));

  Future<Map<String, dynamic>> subjectDetail(String studentId, Object subjectId) async =>
      _map(await post('/api/student/subject_detail',
          {'studentId': studentId, 'subjectId': subjectId}));

  /// One grade incl. competence points. notification.objectId = gradeId.
  Future<Map<String, dynamic>> grade(Object gradeId) async =>
      _map(await post('/api/student/entry/getGrade', {'gradeId': gradeId}));

  /// Profile of the logged-in account. Only roleName, role and name are used;
  /// it also holds sensitive fields (2FA, tax number, e-mail) that the app
  /// never stores or logs.
  Future<Map<String, dynamic>> profile() async {
    final p = _map(await post('/api/profile/get'));
    return {for (final k in ['role', 'roleName', 'name', 'language']) k: p[k]};
  }

  /// Write action, only on explicit user request. Observed answer:
  /// {"success": true, "timeReadTimeStamp": "..."}.
  Future<bool> markMessageRead(Object messageId) async {
    final r = await post('/api/message/markAsRead', {'messageId': messageId});
    return r is Map && r['success'] == true;
  }

  /// Account configuration. Endpoint not confirmed; only used to try to find
  /// the student ID automatically.
  Future<Map<String, dynamic>> config() async {
    try {
      return _map(await post('/api/main/getConfig'));
    } on DrHttpException catch (e) {
      if (e.statusCode != 404 && e.statusCode != 405) rethrow;
      return _map(await get('/api/main/getConfig'));
    }
  }

  void close() => _client.close();
}
