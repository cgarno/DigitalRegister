import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api/dr_api.dart';
import 'data/credentials.dart';
import 'data/demo_data.dart';
import 'data/repository.dart';
import 'models.dart';

enum AppPhase { starting, loggedOut, ready }

/// One login per child (as the register hands them out to parents). The child
/// switcher switches between these accounts.
class AppState extends ChangeNotifier {
  AppPhase phase = AppPhase.starting;
  List<Account> accounts = [];
  int selected = 0;
  final Map<String, RegisterSource> _sources = {};
  final Map<String, ChildData> _data = {};
  bool loading = false;
  String? error;

  Account? get account => accounts.isEmpty ? null : accounts[selected.clamp(0, accounts.length - 1)];
  ChildData? get data => account == null ? null : _data[account!.key];
  bool get isDemo => account?.isDemo ?? false;

  RegisterSource _source(Account a) => _sources.putIfAbsent(
      a.key, () => a.isDemo ? DemoSource() : LiveSource.forAccount(a));

  Future<void> start() async {
    accounts = await AccountStore.load();
    if (accounts.isEmpty) {
      phase = AppPhase.loggedOut;
      notifyListeners();
      return;
    }
    final prefs = await SharedPreferences.getInstance();
    selected = (prefs.getInt('selectedAccount') ?? 0).clamp(0, accounts.length - 1);
    for (final a in accounts) {
      final cached = await BundleCache.load(a.key, '');
      if (cached != null) _data[a.key] = parseBundle(cached);
    }
    phase = AppPhase.ready;
    notifyListeners();
    await refresh();
  }

  /// Checks a login and adds it as a child. Throws a readable message.
  Future<void> addAccount(String school, String username, String password, {String studentId = ''}) async {
    var a = Account(
      baseUrl: normaliseBaseUrl(school),
      username: username.trim(),
      password: password,
      studentId: studentId.trim(),
    );
    if (accounts.any((x) => x.key == a.key)) throw 'Dieser Zugang ist schon eingerichtet.';
    final source = LiveSource.forAccount(a);
    try {
      a = await source.identify(a);
    } on DrAuthException catch (e) {
      source.close();
      throw 'Anmeldung fehlgeschlagen: $e';
    } catch (e) {
      source.close();
      throw 'Register nicht erreichbar. Stimmt die Schuladresse? ($e)';
    }
    _sources[a.key] = source;
    accounts = [...accounts.where((x) => !x.isDemo), a];
    await _activate(accounts.length - 1);
  }

  Future<void> startDemo() async {
    accounts = List.of(demoAccounts);
    await _activate(0);
  }

  Future<void> _activate(int index) async {
    selected = index;
    await AccountStore.save(accounts);
    await _saveSelection();
    phase = AppPhase.ready;
    notifyListeners();
    await refresh();
  }

  Future<void> _saveSelection() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setInt('selectedAccount', selected);
  }

  Future<void> updateAccount(Account updated) async {
    final i = accounts.indexWhere((a) => a.key == updated.key);
    if (i < 0) return;
    accounts[i] = updated;
    _sources.remove(updated.key)?.close();
    await AccountStore.save(accounts);
    notifyListeners();
    if (i == selected) await refresh();
  }

  Future<void> removeAccount(Account a) async {
    _sources.remove(a.key)?.close();
    _data.remove(a.key);
    accounts = accounts.where((x) => x.key != a.key).toList();
    if (accounts.isEmpty) return logout();
    selected = selected.clamp(0, accounts.length - 1);
    await AccountStore.save(accounts);
    await _saveSelection();
    notifyListeners();
  }

  Future<void> logout() async {
    for (final s in _sources.values) {
      s.close();
    }
    _sources.clear();
    accounts = [];
    _data.clear();
    await AccountStore.clear();
    await BundleCache.clear();
    final prefs = await SharedPreferences.getInstance();
    await prefs.clear();
    phase = AppPhase.loggedOut;
    notifyListeners();
  }

  Future<void> selectAccount(int index) async {
    selected = index;
    await _saveSelection();
    notifyListeners();
    if (data == null) await refresh();
  }

  Future<void> refresh() async {
    final a = account;
    if (a == null || loading) return;
    loading = true;
    error = null;
    notifyListeners();
    try {
      final raw = await _source(a).fetch(a);
      await BundleCache.save(a.key, '', raw);
      _data[a.key] = parseBundle(raw);
    } on DrAuthException catch (e) {
      error = 'Anmeldung abgelehnt ($e). Passwort in den Einstellungen prüfen.';
    } catch (e) {
      error = _data[a.key] == null
          ? 'Keine Verbindung zum Register: $e'
          : 'Offline, zeige gespeicherte Daten.';
    } finally {
      loading = false;
      notifyListeners();
    }
  }

  /// Write action on the register, only after the user taps the button.
  Future<bool> markRead(Message m) async {
    final a = account;
    if (a == null || !m.unread) return false;
    try {
      return await _source(a).markMessageRead(m.id);
    } catch (_) {
      return false;
    }
  }
}
