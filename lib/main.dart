import 'dart:io';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'screens/dashboard_screen.dart';
import 'services/api_service.dart';

// Автоматический запуск backend
// Production backend: desktop-сборка на 127.0.0.1:8010 (см. ApiConfig).
// Отдельный backend.exe сборкой не производится, поэтому пробуем только
// явно указанный AI_AUDITOR_BACKEND_EXE или соседний backend.exe для dev.
Future<void> startBackendIfNeeded() async {
  Future<bool> isBackendUp() async {
    try {
      final response = await http.get(ApiConfig.uri('/api/health'), headers: ApiConfig.authHeaders);
      return response.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  if (await isBackendUp()) {
    print('[STARTUP] Backend already running at ${ApiConfig.baseUrl}');
    return;
  }

  print('[STARTUP] Backend not running, attempting to start...');
  try {
    final dir = Directory(Platform.resolvedExecutable).parent.path;
    final configured = Platform.environment['AI_AUDITOR_BACKEND_EXE'];
    final candidates = <String>[
      if (configured != null && configured.isNotEmpty) configured,
      '$dir/backend/backend.exe',
      '$dir/backend.exe',
    ];

    for (final backendPath in candidates) {
      if (await File(backendPath).exists()) {
        await Process.start(backendPath, [], runInShell: true);
        print('[STARTUP] Backend started: $backendPath');
        for (var attempt = 0; attempt < 20; attempt++) {
          await Future<void>.delayed(const Duration(milliseconds: 250));
          if (await isBackendUp()) {
            return;
          }
        }
        break;
      }
    }
    print('[STARTUP] Backend executable not found. '
        'Start the desktop backend (127.0.0.1:8010) or set AI_AUDITOR_BACKEND_EXE.');
  } catch (e) {
    print('[STARTUP] Failed to auto-start backend: ${e.toString()}');
  }
}

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await startBackendIfNeeded();
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AI Auditor',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
        useMaterial3: true,
      ),
      home: const DashboardScreen(),
    );
  }
}

