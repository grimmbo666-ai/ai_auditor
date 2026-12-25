import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../services/api_service.dart';

class ImproveScreen extends StatefulWidget {
  final Map report;
  final String filePath;
  const ImproveScreen({super.key, required this.report, required this.filePath});

  @override
  State<ImproveScreen> createState() => _ImproveScreenState();
}

class _ImproveScreenState extends State<ImproveScreen> {
  List<Map<String, dynamic>> improvements = [];
  bool isLoading = false;

  @override
  void initState() {
    super.initState();
    print('[IMPROVE SCREEN] Report keys: '+ widget.report.keys.toString());
    print('[IMPROVE SCREEN] Issues: '+ widget.report['issues'].toString());
    _generateImprovements();
  }

  Future<void> _generateImprovements() async {
    setState(() => isLoading = true);
    
    try {
      var request = http.MultipartRequest('POST', Uri.parse('${ApiConfig.baseUrl}/api/improve'));
      request.headers.addAll(ApiConfig.authHeaders);
      request.files.add(await http.MultipartFile.fromPath('file', widget.filePath));
      
      // Передаю issues как JSON строку в поле
      String issuesJson = jsonEncode(widget.report['issues'] ?? []);
      request.fields['issues_json'] = issuesJson;
      
      final preview = issuesJson.length > 200 ? issuesJson.substring(0, 200) + '...' : issuesJson;
      print('[IMPROVE SCREEN] Sending issues: ' + preview);
      
      var response = await request.send();
      var responseData = await response.stream.bytesToString();
      var jsonData = jsonDecode(responseData);
      
      print('[IMPROVE SCREEN] Response: ' + jsonData.toString());
      
      setState(() {
        improvements = List<Map<String, dynamic>>.from(jsonData['improvements'] ?? []);
      });
    } catch (e) {
      print('[IMPROVE SCREEN] Error: ' + e.toString());
    } finally {
      setState(() => isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Генератор улучшений')),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : improvements.isEmpty
              ? const Center(child: Text('Нет предложений по улучшению'))
              : ListView.builder(
                  itemCount: improvements.length,
                  itemBuilder: (context, index) {
                    final improvement = improvements[index];
                    return Card(
                      margin: const EdgeInsets.all(8),
                      child: ListTile(
                        title: Text('Строка ${improvement['line_number']}'),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('Было: ${improvement['original']}'),
                            const SizedBox(height: 4),
                            Text('Стало: ${improvement['improved']}', style: const TextStyle(color: Colors.green)),
                          ],
                        ),
                      ),
                    );
                  },
                ),
    );
  }
}
