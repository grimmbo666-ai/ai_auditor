"""Воркер изолированного парсинга документа.

Запускается отдельным процессом (см. DocumentParser.parse): парсеры
PDF/DOCX — нативная поверхность атаки, поэтому падение/зависание воркера
не должно ронять основной процесс, а таймаут убивает только воркер.

Протокол: argv[1] — путь к файлу; stdout — JSON результата парсинга;
все служебные print парсера перенаправлены в stderr; exit != 0 при ошибке.
"""

import contextlib
import json
import os
import sys
import traceback


def worker_main(file_path: str) -> int:
    os.environ["AI_AUDITOR_IN_PARSE_WORKER"] = "1"
    try:
        from auditor.parser import DocumentParseError, DocumentParser

        parser = DocumentParser()
        with contextlib.redirect_stdout(sys.stderr):
            result = parser._parse_local(file_path)
        sys.stdout.write(json.dumps(result, ensure_ascii=False))
        sys.stdout.flush()
        return 0
    except DocumentParseError as exc:
        # Структурированная ошибка (лимиты/невалидный файл): код нужен родителю.
        sys.stdout.write(json.dumps(
            {"__parse_error__": {"message": str(exc), "code": getattr(exc, "code", "document_parse_error")}},
            ensure_ascii=False,
        ))
        sys.stdout.flush()
        return 4
    except Exception:
        traceback.print_exc(file=sys.stderr)
        return 3


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: parser_worker <file_path>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(worker_main(sys.argv[1]))
