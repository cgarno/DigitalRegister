import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../app_state.dart';
import '../background.dart';
import '../data/credentials.dart';
import 'login_page.dart';
import '../models.dart';

final _day = DateFormat('EEEE, d. MMMM', 'de');
final _short = DateFormat('d.M.', 'de');
final _dateTime = DateFormat('d.M.yyyy, HH:mm', 'de');

bool _sameDay(DateTime? a, DateTime b) =>
    a != null && a.year == b.year && a.month == b.month && a.day == b.day;

String _relativeDay(DateTime? d) {
  if (d == null) return '';
  final now = DateTime.now();
  final today = DateTime(now.year, now.month, now.day);
  final diff = DateTime(d.year, d.month, d.day).difference(today).inDays;
  if (diff == 0) return 'Heute';
  if (diff == 1) return 'Morgen';
  if (diff == -1) return 'Gestern';
  return _day.format(d);
}

class HomePage extends StatefulWidget {
  const HomePage({super.key, required this.state});
  final AppState state;

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final s = widget.state;
    final data = s.data;
    final unread = data?.messages.where((m) => m.unread).length ?? 0;
    final pages = [
      _OverviewTab(state: s, onOpenTab: (i) => setState(() => _tab = i)),
      _GradesTab(state: s),
      _TimetableTab(data: data),
      _MessagesTab(state: s),
    ];
    return Scaffold(
      appBar: AppBar(
        title: s.accounts.length > 1
            ? _ChildSwitcher(state: s)
            : Text(s.account?.displayName ?? 'Klassenbuch'),
        actions: [
          IconButton(
            tooltip: 'Aktualisieren',
            onPressed: s.loading ? null : s.refresh,
            icon: s.loading
                ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.refresh),
          ),
          IconButton(
            tooltip: 'Einstellungen',
            icon: const Icon(Icons.settings_outlined),
            onPressed: () => Navigator.of(context)
                .push(MaterialPageRoute<void>(builder: (_) => _SettingsPage(state: s))),
          ),
        ],
      ),
      body: Column(
        children: [
          if (s.isDemo) const _Banner(text: 'Demo-Modus mit erfundenen Daten', icon: Icons.science_outlined),
          if (s.error != null) _Banner(text: s.error!, icon: Icons.cloud_off_outlined, warning: true),
          Expanded(
            child: data == null
                ? Center(child: s.loading ? const CircularProgressIndicator() : const Text('Noch keine Daten'))
                : RefreshIndicator(onRefresh: s.refresh, child: pages[_tab]),
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: [
          const NavigationDestination(icon: Icon(Icons.today_outlined), label: 'Übersicht'),
          const NavigationDestination(icon: Icon(Icons.grade_outlined), label: 'Noten'),
          const NavigationDestination(icon: Icon(Icons.calendar_view_week_outlined), label: 'Stundenplan'),
          NavigationDestination(
            icon: Badge(isLabelVisible: unread > 0, label: Text('$unread'), child: const Icon(Icons.mail_outline)),
            label: 'Mitteilungen',
          ),
        ],
      ),
    );
  }
}

class _ChildSwitcher extends StatelessWidget {
  const _ChildSwitcher({required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    return SegmentedButton<int>(
      showSelectedIcon: false,
      segments: [
        for (var i = 0; i < state.accounts.length; i++)
          ButtonSegment(value: i, label: Text(state.accounts[i].displayName)),
      ],
      selected: {state.selected},
      onSelectionChanged: (v) => state.selectAccount(v.first),
    );
  }
}

class _Banner extends StatelessWidget {
  const _Banner({required this.text, required this.icon, this.warning = false});
  final String text;
  final IconData icon;
  final bool warning;

  @override
  Widget build(BuildContext context) {
    final c = Theme.of(context).colorScheme;
    return Material(
      color: warning ? c.errorContainer : c.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        child: Row(children: [
          Icon(icon, size: 18),
          const SizedBox(width: 8),
          Expanded(child: Text(text)),
        ]),
      ),
    );
  }
}

class _Section extends StatelessWidget {
  const _Section(this.title, {this.action});
  final String title;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 20, 8, 4),
        child: Row(children: [
          Expanded(child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
          ?action,
        ]),
      );
}

// ---------------------------------------------------------------- Overview

class _OverviewTab extends StatelessWidget {
  const _OverviewTab({required this.state, required this.onOpenTab});
  final AppState state;
  final ValueChanged<int> onOpenTab;

  @override
  Widget build(BuildContext context) {
    final data = state.data!;
    final now = DateTime.now();
    final today = data.lessons.where((l) => _sameDay(l.date, now)).toList();
    final nextDay = today.isNotEmpty
        ? null
        : data.lessons.where((l) => l.date != null && l.date!.isAfter(now)).firstOrNull?.date;
    final dayLessons = today.isNotEmpty ? today : data.lessons.where((l) => _sameDay(l.date, nextDay ?? now)).toList();
    final todayStart = DateTime(now.year, now.month, now.day);
    final tasks = data.tasks.where((t) => !t.deleted && (t.date == null || !t.date!.isBefore(todayStart))).take(6);
    final unread = data.messages.where((m) => m.unread).toList();
    final recent = [
      for (final s in data.subjects)
        for (final g in s.grades) (s.name, g)
    ]..sort((a, b) => (b.$2.date ?? DateTime(1970)).compareTo(a.$2.date ?? DateTime(1970)));

    return ListView(
      padding: const EdgeInsets.only(bottom: 24),
      children: [
        if (unread.isNotEmpty)
          Card(
            margin: const EdgeInsets.fromLTRB(16, 16, 16, 0),
            color: Theme.of(context).colorScheme.primaryContainer,
            child: ListTile(
              leading: const Icon(Icons.mark_email_unread_outlined),
              title: Text(unread.length == 1 ? '1 ungelesene Mitteilung' : '${unread.length} ungelesene Mitteilungen'),
              subtitle: Text(unread.first.subject, maxLines: 1, overflow: TextOverflow.ellipsis),
              onTap: () => onOpenTab(3),
            ),
          ),
        _Section(today.isNotEmpty ? 'Heute' : (nextDay != null ? _relativeDay(nextDay) : 'Stundenplan'),
            action: TextButton(onPressed: () => onOpenTab(2), child: const Text('Woche'))),
        if (dayLessons.isEmpty)
          const ListTile(title: Text('Kein Unterricht eingetragen'))
        else
          for (final l in dayLessons) _LessonTile(lesson: l, dense: true),
        const _Section('Hausaufgaben und Prüfungen'),
        if (tasks.isEmpty)
          const ListTile(title: Text('Nichts eingetragen'))
        else
          for (final t in tasks) _TaskTile(task: t),
        _Section('Neueste Noten', action: TextButton(onPressed: () => onOpenTab(1), child: const Text('Alle'))),
        for (final (subject, g) in recent.take(4))
          ListTile(
            leading: _GradeBadge(grade: g),
            title: Text(subject),
            subtitle: Text([g.title.isNotEmpty ? g.title : g.type, if (g.date != null) _short.format(g.date!)]
                .where((e) => e.isNotEmpty)
                .join(' · ')),
          ),
        if (data.absences.count != null) ...[
          const _Section('Abwesenheiten'),
          _AbsenceSummary(absences: data.absences),
        ],
        Padding(
          padding: const EdgeInsets.all(16),
          child: Text('Stand: ${_dateTime.format(data.fetchedAt)}',
              textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
        ),
      ],
    );
  }
}

class _TaskTile extends StatelessWidget {
  const _TaskTile({required this.task});
  final Task task;

  @override
  Widget build(BuildContext context) {
    final c = Theme.of(context).colorScheme;
    final subject = task.subject.isNotEmpty ? task.subject : task.subtitle;
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: task.isExam ? c.tertiaryContainer : c.surfaceContainerHighest,
        child: Icon(task.isExam ? Icons.assignment_late_outlined : Icons.edit_note, size: 20),
      ),
      title: Text(task.title, style: task.done ? const TextStyle(decoration: TextDecoration.lineThrough) : null),
      subtitle: Text([_relativeDay(task.date), subject].where((e) => e.isNotEmpty).join(' · ')),
    );
  }
}

// ------------------------------------------------------------------ Grades

class _GradeBadge extends StatelessWidget {
  const _GradeBadge({required this.grade});
  final Grade grade;

  @override
  Widget build(BuildContext context) {
    final c = Theme.of(context).colorScheme;
    final v = grade.score;
    final color = v == null
        ? c.surfaceContainerHighest
        : v >= 0.65
            ? Colors.green.shade200
            : v >= 0.34
                ? Colors.amber.shade200
                : Colors.red.shade200;
    return Container(
      width: 48,
      height: 44,
      alignment: Alignment.center,
      decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(12)),
      child: Text(grade.badge,
          style: TextStyle(
              fontWeight: FontWeight.bold, color: Colors.black87, fontSize: grade.isPoints ? 13 : 14)),
    );
  }
}

class _GradesTab extends StatelessWidget {
  const _GradesTab({required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    final subjects = state.data?.subjects ?? [];
    final t = Theme.of(context);
    if (subjects.isEmpty) {
      final noId = state.account != null && state.account!.studentId.isEmpty && !state.isDemo;
      return ListView(padding: const EdgeInsets.all(16), children: [
        Text(noId ? 'Noten brauchen die Schüler-ID' : 'Noch keine Noten', style: t.textTheme.titleMedium),
        if (noId) ...[
          const SizedBox(height: 8),
          const Text('Die App konnte die interne Schüler-ID dieses Zugangs nicht automatisch ermitteln. '
              'Trag sie unter Einstellungen beim Kind ein, dann erscheinen Noten und Beobachtungen.'),
        ],
      ]);
    }
    final averages = subjects.map((s) => s.average).whereType<double>().toList();
    final overall = averages.isEmpty ? null : averages.reduce((a, b) => a + b) / averages.length;
    final sorted = [...subjects]
      ..sort((a, b) => (b.lastEntry ?? DateTime(1970)).compareTo(a.lastEntry ?? DateTime(1970)));
    return ListView(
      padding: const EdgeInsets.only(bottom: 24),
      children: [
        if (overall != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
            child: Row(children: [
              Text('Gesamtschnitt', style: t.textTheme.titleMedium),
              const Spacer(),
              Text(overall.toStringAsFixed(2), style: t.textTheme.headlineSmall),
            ]),
          ),
        for (final s in sorted)
          ExpansionTile(
            title: Text(s.name),
            subtitle: Text([
              if (s.grades.isNotEmpty) '${s.grades.length} ${s.grades.length == 1 ? 'Bewertung' : 'Bewertungen'}',
              if (s.observations.isNotEmpty)
                '${s.observations.length} ${s.observations.length == 1 ? 'Beobachtung' : 'Beobachtungen'}',
              if (s.lastEntry != null) 'zuletzt ${_short.format(s.lastEntry!)}',
            ].join(' · ')),
            trailing: Text(
              s.average?.toStringAsFixed(2) ??
                  (s.pointsAverage != null ? '${s.pointsAverage!.toStringAsFixed(1)}/6' : '–'),
              style: t.textTheme.titleMedium,
            ),
            children: [
              for (final g in s.grades) _GradeTile(grade: g),
              for (final o in s.observations)
                ListTile(
                  leading: const SizedBox(width: 48, child: Icon(Icons.visibility_outlined)),
                  title: Text(o.type.isNotEmpty ? o.type : 'Beobachtung'),
                  subtitle: Text([if (o.date != null) _short.format(o.date!), if (o.note.isNotEmpty) o.note].join(' · ')),
                ),
            ],
          ),
      ],
    );
  }
}

class _GradeTile extends StatelessWidget {
  const _GradeTile({required this.grade});
  final Grade grade;

  @override
  Widget build(BuildContext context) {
    final g = grade;
    final lines = [
      [
        if (g.date != null) _short.format(g.date!),
        if (g.type.isNotEmpty && g.title.isNotEmpty) g.type,
        if (g.description.isNotEmpty) g.description,
        if (g.weight != 1) 'Gewichtung ${(g.weight * 100).round()} %',
      ].join(' · '),
      for (final c in g.competences)
        if (c.points != null) '${c.name}: ${c.pointsText}',
    ];
    return ListTile(
      leading: _GradeBadge(grade: g),
      title: Text(g.title.isNotEmpty ? g.title : (g.type.isNotEmpty ? g.type : 'Bewertung')),
      subtitle: Text(lines.where((l) => l.isNotEmpty).join('\n')),
      isThreeLine: g.competences.isNotEmpty,
    );
  }
}

// ---------------------------------------------------------------- Absences

class _AbsenceSummary extends StatelessWidget {
  const _AbsenceSummary({required this.absences});
  final Absences absences;

  @override
  Widget build(BuildContext context) {
    final a = absences;
    final open = a.notJustified ?? 0;
    return ListTile(
      leading: Icon(open > 0 ? Icons.warning_amber_outlined : Icons.event_busy_outlined,
          color: open > 0 ? Theme.of(context).colorScheme.error : null),
      title: Text([
        '${a.count} ${a.count == 1 ? 'Abwesenheit' : 'Abwesenheiten'}',
        if (a.percentage != null) '${a.percentage!.toStringAsFixed(1).replaceAll('.', ',')} %',
      ].join(' · ')),
      subtitle: Text([
        open > 0 ? '$open nicht entschuldigt' : 'alle entschuldigt',
        if ((a.delayed ?? 0) > 0) '${a.delayed} ${a.delayed == 1 ? 'Verspätung' : 'Verspätungen'}',
      ].join(' · ')),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => Navigator.of(context)
          .push(MaterialPageRoute<void>(builder: (_) => _AbsencesPage(absences: a))),
    );
  }
}

class _AbsencesPage extends StatelessWidget {
  const _AbsencesPage({required this.absences});
  final Absences absences;

  @override
  Widget build(BuildContext context) {
    Widget day(AbsenceDay d) => ListTile(
          leading: Icon(d.isJustified ? Icons.check_circle_outline : Icons.help_outline,
              color: d.isJustified ? Colors.green : Theme.of(context).colorScheme.error),
          title: Text(d.date == null ? 'Unbekanntes Datum' : _day.format(d.date!)),
          subtitle: Text([
            '${d.lessons} ${d.lessons == 1 ? 'Stunde' : 'Stunden'}',
            if (d.minutes > 0) '${d.minutes} Min.',
            d.isJustified ? 'entschuldigt' : 'nicht bestätigt',
            if (d.note.isNotEmpty) d.note,
          ].join(' · ')),
        );
    return Scaffold(
      appBar: AppBar(title: const Text('Abwesenheiten')),
      body: ListView(children: [
        _AbsenceSummaryHeader(absences: absences),
        if (absences.future.isNotEmpty) ...[
          const _Section('Vorgemerkt'),
          for (final d in absences.future) day(d),
        ],
        const _Section('Bisher'),
        if (absences.days.isEmpty) const ListTile(title: Text('Keine Abwesenheiten')),
        for (final d in absences.days) day(d),
      ]),
    );
  }
}

class _AbsenceSummaryHeader extends StatelessWidget {
  const _AbsenceSummaryHeader({required this.absences});
  final Absences absences;

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context);
    Widget stat(String label, String value) => Expanded(
          child: Column(children: [
            Text(value, style: t.textTheme.headlineSmall),
            Text(label, style: t.textTheme.bodySmall, textAlign: TextAlign.center),
          ]),
        );
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Row(children: [
        stat('Abwesenheiten', '${absences.count ?? '–'}'),
        stat('Prozent', absences.percentage == null ? '–' : '${absences.percentage!.toStringAsFixed(1).replaceAll('.', ',')} %'),
        stat('nicht entschuldigt', '${absences.notJustified ?? '–'}'),
        stat('Verspätungen', '${absences.delayed ?? '–'}'),
      ]),
    );
  }
}

// --------------------------------------------------------------- Timetable

class _LessonTile extends StatelessWidget {
  const _LessonTile({required this.lesson, this.dense = false});
  final Lesson lesson;
  final bool dense;

  @override
  Widget build(BuildContext context) {
    final c = Theme.of(context).colorScheme;
    final status = lesson.cancelled
        ? 'Entfällt'
        : lesson.substitute
            ? 'Vertretung'
            : null;
    return ListTile(
      dense: dense,
      leading: SizedBox(
        width: 48,
        child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
          Text('${lesson.hour ?? ''}.', style: const TextStyle(fontWeight: FontWeight.bold)),
          Text(lesson.start, style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
      title: Text(
        lesson.subject,
        style: lesson.cancelled ? TextStyle(decoration: TextDecoration.lineThrough, color: c.outline) : null,
      ),
      subtitle: Text([...lesson.teachers, if (lesson.room.isNotEmpty) 'Raum ${lesson.room}'].join(' · ')),
      trailing: status == null
          ? null
          : Chip(
              label: Text(status),
              backgroundColor: lesson.cancelled ? c.errorContainer : c.tertiaryContainer,
              visualDensity: VisualDensity.compact,
            ),
    );
  }
}

class _TimetableTab extends StatelessWidget {
  const _TimetableTab({required this.data});
  final ChildData? data;

  @override
  Widget build(BuildContext context) {
    final lessons = data?.lessons ?? [];
    final byDay = <DateTime, List<Lesson>>{};
    for (final l in lessons) {
      if (l.date == null) continue;
      byDay.putIfAbsent(DateTime(l.date!.year, l.date!.month, l.date!.day), () => []).add(l);
    }
    if (byDay.isEmpty) {
      return ListView(children: const [ListTile(title: Text('Kein Stundenplan verfügbar'))]);
    }
    return ListView(
      padding: const EdgeInsets.only(bottom: 24),
      children: [
        for (final e in byDay.entries) ...[
          _Section(_relativeDay(e.key)),
          for (final l in e.value) _LessonTile(lesson: l),
        ],
      ],
    );
  }
}

// ---------------------------------------------------------------- Messages

class _MessagesTab extends StatelessWidget {
  const _MessagesTab({required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    final messages = state.data?.messages ?? [];
    if (messages.isEmpty) {
      return ListView(children: const [ListTile(title: Text('Keine Mitteilungen'))]);
    }
    return ListView.separated(
      itemCount: messages.length,
      separatorBuilder: (_, _) => const Divider(height: 1),
      itemBuilder: (context, i) {
        final m = messages[i];
        return ListTile(
          leading: Icon(m.unread ? Icons.mark_email_unread : Icons.drafts_outlined,
              color: m.unread ? Theme.of(context).colorScheme.primary : null),
          title: Text(m.subject,
              style: m.unread ? const TextStyle(fontWeight: FontWeight.bold) : null,
              maxLines: 2,
              overflow: TextOverflow.ellipsis),
          subtitle: Text([m.sender, if (m.sent != null) _short.format(m.sent!)].join(' · ')),
          onTap: () => Navigator.of(context)
              .push(MaterialPageRoute<void>(builder: (_) => _MessagePage(state: state, message: m))),
        );
      },
    );
  }
}

class _MessagePage extends StatefulWidget {
  const _MessagePage({required this.state, required this.message});
  final AppState state;
  final Message message;

  @override
  State<_MessagePage> createState() => _MessagePageState();
}

class _MessagePageState extends State<_MessagePage> {
  bool _marked = false;

  @override
  Widget build(BuildContext context) {
    final m = widget.message;
    final t = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Mitteilung')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(m.subject, style: t.textTheme.titleLarge),
          const SizedBox(height: 4),
          Text([m.sender, if (m.sent != null) _dateTime.format(m.sent!)].join(' · '), style: t.textTheme.bodySmall),
          const Divider(height: 32),
          SelectableText(m.text, style: t.textTheme.bodyLarge),
          if (m.attachments.isNotEmpty) ...[
            const SizedBox(height: 24),
            Text('Anhänge', style: t.textTheme.titleSmall),
            for (final a in m.attachments)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.attach_file),
                title: Text(a),
                subtitle: const Text('Download folgt in einer späteren Version'),
              ),
          ],
          if (m.unread && !_marked) ...[
            const SizedBox(height: 24),
            OutlinedButton.icon(
              icon: const Icon(Icons.done),
              label: const Text('Als gelesen markieren'),
              onPressed: () async {
                final ok = await widget.state.markRead(m);
                if (!context.mounted) return;
                if (ok) {
                  setState(() => _marked = true);
                  widget.state.refresh();
                } else {
                  ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Das Register hat die Markierung nicht bestätigt.')));
                }
              },
            ),
          ],
        ],
      ),
    );
  }
}

// ---------------------------------------------------------------- Settings

class _SettingsPage extends StatefulWidget {
  const _SettingsPage({required this.state});
  final AppState state;

  @override
  State<_SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<_SettingsPage> {
  bool _background = false;

  Future<void> _editAccount(BuildContext context, Account a) async {
    final name = TextEditingController(text: a.childName);
    final sid = TextEditingController(text: a.studentId);
    final pw = TextEditingController();
    final result = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(a.displayName),
        content: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(controller: name, decoration: const InputDecoration(labelText: 'Name des Kindes')),
            TextField(
              controller: sid,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Schüler-ID', helperText: 'Für Noten und Beobachtungen'),
            ),
            TextField(
              controller: pw,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'Neues Passwort', helperText: 'Leer lassen, wenn unverändert'),
            ),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, 'remove'), child: const Text('Entfernen')),
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Abbrechen')),
          FilledButton(onPressed: () => Navigator.pop(ctx, 'save'), child: const Text('Speichern')),
        ],
      ),
    );
    if (result == 'save') {
      await widget.state.updateAccount(a.copyWith(
        childName: name.text.trim(),
        studentId: sid.text.trim(),
        password: pw.text.isEmpty ? null : pw.text,
      ));
    } else if (result == 'remove') {
      await widget.state.removeAccount(a);
      if (context.mounted && widget.state.accounts.isEmpty) Navigator.of(context).pop();
    }
    if (mounted) setState(() {});
  }

  @override
  void initState() {
    super.initState();
    SharedPreferences.getInstance().then((p) {
      if (mounted) setState(() => _background = p.getBool('backgroundChecks') ?? false);
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.state;
    return Scaffold(
      appBar: AppBar(title: const Text('Einstellungen')),
      body: ListView(
        children: [
          const _Section('Kinder'),
          for (final a in s.accounts)
            ListTile(
              leading: const Icon(Icons.child_care_outlined),
              title: Text(a.displayName),
              subtitle: Text(a.isDemo
                  ? 'Demo, erfundene Daten'
                  : [
                      a.username,
                      Uri.tryParse(a.baseUrl)?.host ?? '',
                      a.studentId.isEmpty ? 'Schüler-ID fehlt' : 'Schüler-ID ${a.studentId}',
                    ].join(' · ')),
              trailing: a.isDemo ? null : const Icon(Icons.edit_outlined),
              onTap: a.isDemo ? null : () => _editAccount(context, a),
            ),
          if (!s.isDemo)
            ListTile(
              leading: const Icon(Icons.person_add_alt),
              title: const Text('Weiteres Kind hinzufügen'),
              subtitle: const Text('Mit dem Zugang des Kindes (z. B. „Eltern-Account 2“)'),
              onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(
                  builder: (_) => ListenableBuilder(
                      listenable: s, builder: (_, _) => LoginPage(state: s, addChild: true)))),
            ),
          const Divider(),
          SwitchListTile(
            secondary: const Icon(Icons.notifications_outlined),
            title: const Text('Benachrichtigungen'),
            subtitle: Text(backgroundSupported
                ? 'Etwa alle 30 Minuten nach neuen Noten und Mitteilungen sehen'
                : 'Auf diesem Gerät noch nicht verfügbar'),
            value: _background,
            onChanged: backgroundSupported && !s.isDemo
                ? (v) async {
                    await enableBackgroundChecks(v);
                    setState(() => _background = v);
                  }
                : null,
          ),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.logout),
            title: const Text('Abmelden'),
            subtitle: const Text('Löscht alle Zugänge und gespeicherten Daten von diesem Gerät'),
            onTap: () async {
              await enableBackgroundChecks(false);
              await s.logout();
              if (context.mounted) Navigator.of(context).pop();
            },
          ),
          const AboutListTile(
            icon: Icon(Icons.info_outline),
            applicationName: 'Klassenbuch',
            aboutBoxChildren: [
              Text('Inoffizielle App für das Digitale Register. Nicht mit dem Anbieter verbunden.'),
            ],
          ),
        ],
      ),
    );
  }
}
