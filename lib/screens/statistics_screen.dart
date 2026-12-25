import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'dart:convert';
import 'package:fl_chart/fl_chart.dart';
import '../services/api_service.dart';

class StatisticsScreen extends StatefulWidget {
  const StatisticsScreen({super.key});

  @override
  State<StatisticsScreen> createState() => _StatisticsScreenState();
}

class _StatisticsScreenState extends State<StatisticsScreen> {
  List _reports = [];
  bool _isLoading = true;

  int _safeInt(dynamic value) {
    if (value == null) return 0;
    if (value is int) return value;
    if (value is double) return value.toInt();
    if (value is String) return int.tryParse(value) ?? 0;
    return 0;
  }

  double _safeDouble(dynamic value) {
    if (value == null) return 0.0;
    if (value is double) return value;
    if (value is int) return value.toDouble();
    if (value is String) return double.tryParse(value) ?? 0.0;
    return 0.0;
  }

  @override
  void initState() {
    super.initState();
    _loadStatistics();
  }

  Future<void> _loadStatistics() async {
    setState(() => _isLoading = true);
    try {
      var response = await http.get(Uri.parse('${ApiConfig.baseUrl}/api/history'), headers: ApiConfig.authHeaders);
      if (response.statusCode == 200) {
        setState(() {
          _reports = jsonDecode(response.body);
          _isLoading = false;
        });
      }
    } catch (e) {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return Scaffold(
        appBar: AppBar(title: const Text('Статистика')),
        body: const Center(child: CircularProgressIndicator()),
      );
    }

    // Считаем статистику
    int totalChecks = _reports.length;
    double avgScore = 0;
    int totalIssues = 0;
    
    if (totalChecks > 0) {
      double sum = 0;
      for (var r in _reports) {
        sum += _safeDouble(r['quality_score']);
        totalIssues += _safeInt(r['total_issues']);
      }
      avgScore = sum / totalChecks;
    }

    // Данные для графика оценок
    List<FlSpot> scoreSpots = [];
    for (int i = 0; i < _reports.length; i++) {
      scoreSpots.add(FlSpot(i.toDouble(), _safeDouble(_reports[i]['quality_score'])));
    }

    // Данные для круговой диаграммы (распределение по оценкам)
    int excellent = 0; // 8-10
    int good = 0;      // 5-7
    int poor = 0;      // 0-4
    
    for (var r in _reports) {
      double score = _safeDouble(r['quality_score']);
      if (score >= 8) {
        excellent++;
      } else if (score >= 5) {
        good++;
      } else {
        poor++;
      }
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Статистика'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Общая статистика
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Общая статистика',
                      style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.spaceAround,
                      children: [
                        _statCard('Проверок', totalChecks.toString(), Icons.analytics, Colors.blue),
                        _statCard('Средний балл', avgScore.toStringAsFixed(1), Icons.star, Colors.orange),
                        _statCard('Всего проблем', totalIssues.toString(), Icons.bug_report, Colors.red),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),
            
            // График динамики оценок
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Динамика оценок',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 16),
                    SizedBox(
                      height: 200,
                      child: LineChart(
                        LineChartData(
                          gridData: FlGridData(show: true),
                          titlesData: FlTitlesData(show: true),
                          borderData: FlBorderData(show: true),
                          lineBarsData: [
                            LineChartBarData(
                              spots: scoreSpots,
                              isCurved: true,
                              color: Colors.blue,
                              barWidth: 3,
                              dotData: FlDotData(show: true),
                              belowBarData: BarAreaData(show: true, color: Colors.blue.withOpacity(0.2)),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),
            
            // Круговая диаграмма распределения
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Распределение оценок',
                      style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                    const SizedBox(height: 16),
                    SizedBox(
                      height: 200,
                      child: PieChart(
                        PieChartData(
                          sections: [
                            PieChartSectionData(
                              value: excellent.toDouble(),
                              title: 'Отличные\n$excellent',
                              color: Colors.green,
                              radius: 50,
                              titleStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.white),
                            ),
                            PieChartSectionData(
                              value: good.toDouble(),
                              title: 'Хорошие\n$good',
                              color: Colors.orange,
                              radius: 50,
                              titleStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.white),
                            ),
                            PieChartSectionData(
                              value: poor.toDouble(),
                              title: 'Плохие\n$poor',
                              color: Colors.red,
                              radius: 50,
                              titleStyle: const TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.white),
                            ),
                          ],
                          sectionsSpace: 2,
                          centerSpaceRadius: 40,
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        _legendItem('Отличные (8-10)', Colors.green),
                        const SizedBox(width: 16),
                        _legendItem('Хорошие (5-7)', Colors.orange),
                        const SizedBox(width: 16),
                        _legendItem('Плохие (0-4)', Colors.red),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 20),
            
            // Статистика по файлам
            const Text(
              'По файлам',
              style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 12),
            
            ..._getTopFiles().map((entry) {
              String fileName = entry['name'] as String;
              int checks = entry['checks'] as int;
              double avgScore = entry['avgScore'] as double;
              int totalIssues = entry['totalIssues'] as int;
              
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: avgScore >= 8 ? Colors.green : avgScore >= 5 ? Colors.orange : Colors.red,
                    child: Text(
                      avgScore.toStringAsFixed(1),
                      style: const TextStyle(color: Colors.white, fontWeight: FontWeight.bold),
                    ),
                  ),
                  title: Text(fileName),
                  subtitle: Text('$checks проверок · $totalIssues проблем'),
                  isThreeLine: false,
                ),
              );
            }),
          ],
        ),
      ),
    );
  }

  Widget _statCard(String label, String value, IconData icon, Color color) {
    return Column(
      children: [
        Icon(icon, size: 32, color: color),
        const SizedBox(height: 8),
        Text(
          value,
          style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: color),
        ),
        const SizedBox(height: 4),
        Text(label, style: const TextStyle(fontSize: 12, color: Colors.grey)),
      ],
    );
  }

  Widget _legendItem(String label, Color color) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 16,
          height: 16,
          decoration: BoxDecoration(
            color: color,
            shape: BoxShape.circle,
          ),
        ),
        const SizedBox(width: 8),
        Text(label, style: const TextStyle(fontSize: 12)),
      ],
    );
  }

  List<Map<String, dynamic>> _getTopFiles() {
    Map<String, List> byFile = {};
    for (var r in _reports) {
      String name = r['file_name'] ?? 'Неизвестно';
      if (!byFile.containsKey(name)) {
        byFile[name] = [];
      }
      byFile[name]!.add(r);
    }

    List<Map<String, dynamic>> result = [];
    byFile.forEach((fileName, checks) {
      double sum = 0;
      int totalIssues = 0;
      for (var c in checks) {
        sum += _safeDouble(c['quality_score']);
        totalIssues += _safeInt(c['total_issues']);
      }
      double avgScore = sum / checks.length;
      
      result.add({
        'name': fileName,
        'checks': checks.length,
        'avgScore': avgScore,
        'totalIssues': totalIssues,
      });
    });

    result.sort((a, b) => (b['avgScore'] as double).compareTo(a['avgScore'] as double));
    return result;
  }
}
