import 'package:material_ui/material_ui.dart';

import '../app_state.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key, required this.state, this.addChild = false});
  final AppState state;

  /// Opened from the settings to add the login of another child.
  final bool addChild;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _school = TextEditingController();
  final _user = TextEditingController();
  final _password = TextEditingController();
  final _studentId = TextEditingController();
  bool _advanced = false;

  @override
  void initState() {
    super.initState();
    final current = widget.state.account;
    if (widget.addChild && current != null && !current.isDemo) {
      _school.text = Uri.tryParse(current.baseUrl)?.host ?? '';
    }
  }
  bool _busy = false;
  bool _hidePassword = true;
  String? _error;

  Future<void> _run(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    return Scaffold(
      appBar: widget.addChild ? AppBar(title: const Text('Weiteres Kind')) : null,
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: ListView(
              padding: const EdgeInsets.all(24),
              shrinkWrap: true,
              children: [
                if (!widget.addChild) ...[
                  Icon(Icons.school_outlined, size: 56, color: t.colorScheme.primary),
                  const SizedBox(height: 12),
                  Text('Klassenbuch', textAlign: TextAlign.center, style: t.textTheme.headlineMedium),
                  const SizedBox(height: 4),
                  Text('Für das Digitale Register in Südtirol',
                      textAlign: TextAlign.center, style: t.textTheme.bodyMedium),
                  const SizedBox(height: 28),
                ] else ...[
                  Text(
                    'Eltern bekommen vom Register einen eigenen Zugang pro Kind '
                    '(„Eltern-Account 1“, „Eltern-Account 2“ …). Gib hier den Zugang des weiteren Kindes ein.',
                    style: t.textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 20),
                ],
                TextField(
                  controller: _school,
                  decoration: const InputDecoration(
                    labelText: 'Schuladresse',
                    hintText: 'z. B. meineschule.digitalesregister.it',
                    border: OutlineInputBorder(),
                  ),
                  keyboardType: TextInputType.url,
                  autocorrect: false,
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _user,
                  decoration: const InputDecoration(labelText: 'Benutzername', border: OutlineInputBorder()),
                  autocorrect: false,
                  autofillHints: const [AutofillHints.username],
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _password,
                  obscureText: _hidePassword,
                  autofillHints: const [AutofillHints.password],
                  decoration: InputDecoration(
                    labelText: 'Passwort',
                    border: const OutlineInputBorder(),
                    suffixIcon: IconButton(
                      icon: Icon(_hidePassword ? Icons.visibility : Icons.visibility_off),
                      onPressed: () => setState(() => _hidePassword = !_hidePassword),
                    ),
                  ),
                  onSubmitted: (_) => _login(),
                ),
                if (_advanced) ...[
                  const SizedBox(height: 12),
                  TextField(
                    controller: _studentId,
                    keyboardType: TextInputType.number,
                    decoration: const InputDecoration(
                      labelText: 'Schüler-ID (optional)',
                      helperText: 'Nur nötig, wenn nach der Anmeldung keine Noten erscheinen',
                      border: OutlineInputBorder(),
                    ),
                  ),
                ] else
                  Align(
                    alignment: Alignment.centerLeft,
                    child: TextButton(
                      onPressed: () => setState(() => _advanced = true),
                      child: const Text('Erweitert'),
                    ),
                  ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: TextStyle(color: t.colorScheme.error)),
                ],
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _busy ? null : _login,
                  child: _busy
                      ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                      : Text(widget.addChild ? 'Kind hinzufügen' : 'Anmelden'),
                ),
                if (!widget.addChild) ...[
                  const SizedBox(height: 8),
                  TextButton(
                    onPressed: _busy ? null : () => _run(widget.state.startDemo),
                    child: const Text('Demo ansehen, ohne Konto'),
                  ),
                ],
                const SizedBox(height: 16),
                Text(
                  'Inoffizielle App, nicht mit dem Anbieter des Digitalen Registers verbunden. '
                  'Deine Zugangsdaten bleiben verschlüsselt auf diesem Gerät und werden nur an den '
                  'Server deiner Schule gesendet.',
                  textAlign: TextAlign.center,
                  style: t.textTheme.bodySmall,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _login() {
    if (_school.text.trim().isEmpty || _user.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _error = 'Bitte Schuladresse, Benutzername und Passwort eingeben.');
      return;
    }
    _run(() async {
      await widget.state.addAccount(_school.text, _user.text, _password.text, studentId: _studentId.text);
      if (widget.addChild && mounted) Navigator.of(context).pop();
    });
  }
}
