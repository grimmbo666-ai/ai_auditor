import 'package:flutter/material.dart';
import 'package:file_picker/file_picker.dart';
import 'package:http/http.dart' as http;
import 'dart:convert';
import '../services/api_service.dart';

class DiffScreen extends StatefulWidget {
  const DiffScreen({super.key});

  @override
  State<DiffScreen> createState() => _DiffScreenState();
}

class _DiffScreenState extends State<DiffScreen> {
  String? _file1Name, _file1Path, _file2Name, _file2Path;
  bool _isComparing = false;
  Map? _diffResult;

  Future<void> _selectFile1() async {
    FilePickerResult? result = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: ['docx', 'pdf', 'txt']);
    if (result != null) setState(() { _file1Name = result.files.single.name; _file1Path = result.files.single.path; });
  }

  Future<void> _selectFile2() async {
    FilePickerResult? result = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: ['docx', 'pdf', 'txt']);
    if (result != null) setState(() { _file2Name = result.files.single.name; _file2Path = result.files.single.path; });
  }

  Future<void> _compare() async {
    if (_file1Path == null || _file2Path == null) return;
    setState(() { _isComparing = true; _diffResult = null; });
    try {
      var request = http.MultipartRequest('POST', Uri.parse('${ApiConfig.baseUrl}/api/compare'));
      request.headers.addAll(ApiConfig.authHeaders);
      request.files.add(await http.MultipartFile.fromPath('file1', _file1Path!));
      request.files.add(await http.MultipartFile.fromPath('file2', _file2Path!));
      var response = await request.send();
      var jsonData = jsonDecode(await response.stream.bytesToString());
      setState(() { _diffResult = jsonData; _isComparing = false; });
    } catch (e) {
      setState(() => _isComparing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: () => Navigator.pop(context)),title: const Text('Сравнение версий')),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(children: [
          Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(children: [
            Row(children: [
              Expanded(child: Column(children: [const Text('Версия 1 (старая)', style: TextStyle(fontWeight: FontWeight.bold)), const SizedBox(height: 8), ElevatedButton.icon(onPressed: _selectFile1, icon: const Icon(Icons.upload_file), label: Text(_file1Name ?? 'Выбрать файл'))])),
              const SizedBox(width: 16),
              const Icon(Icons.compare_arrows, size: 32),
              const SizedBox(width: 16),
              Expanded(child: Column(children: [const Text('Версия 2 (новая)', style: TextStyle(fontWeight: FontWeight.bold)), const SizedBox(height: 8), ElevatedButton.icon(onPressed: _selectFile2, icon: const Icon(Icons.upload_file), label: Text(_file2Name ?? 'Выбрать файл'))])),
            ]),
            const SizedBox(height: 16),
            if (_file1Name != null && _file2Name != null) ElevatedButton.icon(onPressed: _isComparing ? null : _compare, icon: _isComparing ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.compare), label: Text(_isComparing ? 'Сравниваю...' : 'Сравнить')),
          ]))),
          if (_diffResult != null) ...[_buildStatsCard(), const SizedBox(height: 16), _buildChangesList()],
        ]),
      ),
    );
  }

  Widget _buildStatsCard() {
    final stats = _diffResult!['stats'];
    return Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(children: [const Text('Статистика изменений', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)), const SizedBox(height: 16), Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [_stat('Всего', stats['total_changes'], Colors.blue), _stat('Добавлено', stats['added_count'], Colors.green), _stat('Удалено', stats['removed_count'], Colors.red), _stat('Изменено', stats['changed_count'], Colors.orange)])])));
  }

  Widget _buildChangesList() {
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Text('Изменения', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)), const SizedBox(height: 8), ...(_diffResult!['added'] as List? ?? []).map((item) => Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Text('Добавлено:', style: TextStyle(fontWeight: FontWeight.bold, color: Colors.green)), Text(item['text'] ?? '')])))), ...(_diffResult!['removed'] as List? ?? []).map((item) => Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Text('Удалено:', style: TextStyle(fontWeight: FontWeight.bold, color: Colors.red)), Text(item['text'] ?? '')]))))]);
  }

  Widget _stat(String label, int value, Color color) => Column(children: [Text(value.toString(), style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: color)), Text(label)]);
}
