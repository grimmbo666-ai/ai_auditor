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

  static Uri uri(String path) {
    final normalized = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$baseUrl$normalized');
  }
}
