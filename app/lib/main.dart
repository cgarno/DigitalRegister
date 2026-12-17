import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';

import 'app_state.dart';
import 'background.dart';
import 'ui/home_page.dart';
import 'ui/login_page.dart';

const appName = 'Klassenbuch';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('de');
  await initNotifications();
  final state = AppState();
  runApp(KlassenbuchApp(state: state));
  state.start();
}

class KlassenbuchApp extends StatelessWidget {
  const KlassenbuchApp({super.key, required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    ThemeData theme(Brightness b) => ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF1F6F5C), brightness: b),
          useMaterial3: true,
        );
    return MaterialApp(
      title: appName,
      debugShowCheckedModeBanner: false,
      theme: theme(Brightness.light),
      darkTheme: theme(Brightness.dark),
      home: ListenableBuilder(
        listenable: state,
        builder: (context, _) => switch (state.phase) {
          AppPhase.starting => const Scaffold(body: Center(child: CircularProgressIndicator())),
          AppPhase.loggedOut => LoginPage(state: state),
          AppPhase.ready => HomePage(state: state),
        },
      ),
    );
  }
}
