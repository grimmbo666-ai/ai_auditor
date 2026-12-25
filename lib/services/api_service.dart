/// Единая конфигурация адреса backend для всего Flutter приложения.
///
/// Десктопный backend (production Variant B) слушает 127.0.0.1:8010.
/// Для dev-сервера на другом адресе переопределите при запуске:
///   flutter run --dart-define=API_BASE_URL=http://127.0.0.1:8000
class ApiConfig {
  ApiConfig._();

  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8010',
  );

  /// Токен сессии локального API (desktop-лаунчер/user-data).
  /// Запуск: flutter run --dart-define=AI_AUDITOR_SESSION_TOKEN=...
  static const String sessionToken = String.fromEnvironment(
    'AI_AUDITOR_SESSION_TOKEN',
  );

  static Map<String, String> get authHeaders => sessionToken.isEmpty
      ? const <String, String>{}
      : <String, String>{'X-AI-Auditor-Session': sessionToken};

  static Uri uri(String path) {
    final normalized = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$baseUrl$normalized');
  }
}
