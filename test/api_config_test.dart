import 'package:flutter_test/flutter_test.dart';

import 'package:ai_auditor/services/api_service.dart';

void main() {
  group('ApiConfig', () {
    test('baseUrl не пустой и указывает на локальный backend', () {
      expect(ApiConfig.baseUrl, isNotEmpty);
      expect(ApiConfig.baseUrl, startsWith('http'));
    });

    test('uri собирает путь относительно baseUrl', () {
      final uri = ApiConfig.uri('/api/health');
      expect(uri.path, '/api/health');
      expect('${uri.scheme}://${uri.host}:${uri.port}', ApiConfig.baseUrl);
    });

    test('uri добавляет ведущий слэш при его отсутствии', () {
      final uri = ApiConfig.uri('api/history');
      expect(uri.path, '/api/history');
    });
  });
}
