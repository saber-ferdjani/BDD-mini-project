# BDD-mini-project

## الحلول

تم تنفيذ المشروع في مجلد `soluchin` على ثلاث مراحل:

### Lab 01 - Heap File

يقوم بتنظيم الملف في صفحات بحجم 4096 بايت، ويحتوي كل جزء من الصفحة على بيانات السجلات وSlot Table ومعلومات المساحة الحرة في النهاية.

- إنشاء وقراءة وكتابة الصفحات.
- حساب المساحة الحرة في الصفحة.
- إدخال سجل واختيار صفحة مناسبة له أو إنشاء صفحة جديدة.
- قراءة سجل أو كل السجلات من الملف.

الملفات: [heap_file.py](soluchin/lab-1/heap_file.py) و[test_heap_file.py](soluchin/lab-1/test_heap_file.py).

### Lab 02 - سجلات JSON الثنائية

يحوّل السجل بين القاموس وbytes حسب نوع كل حقل في جدول JSON.

- `int` بحجم 4 بايت و`float` بحجم 4 بايت.
- `char(n)` بحجم ثابت n بايت.
- `varchar(n)` ببايت واحد للطول ثم n بايت للبيانات.
- إدخال السجل المشفر في Heap File وقراءة وفك ترميز السجلات.

الملفات: [structured_records.py](soluchin/lab-2/structured_records.py) و[test_structured_records.py](soluchin/lab-2/test_structured_records.py).

### Lab 03 - معالج الاستعلامات

يدعم أوامر SQL المبسطة:

- تحليل وتنفيذ `SELECT` مع اختيار الحقول وشرط `WHERE`.
- تحليل وتنفيذ `INSERT`.
- دعم عدة شروط باستخدام `AND`.
- دعم المقارنات `=`, `!=`, `>`, `<`, `>=`, `<=`.

الملفات: [query_processor.py](soluchin/lab-3/query_processor.py) و[test_query_processor.py](soluchin/lab-3/test_query_processor.py).

## تشغيل الاختبارات

نفّذ من مجلد المشروع:

```bash
cd soluchin/lab-1 && python3 -m unittest -v test_heap_file.py
cd ../lab-2 && python3 -m unittest -v test_structured_records.py
cd ../lab-3 && python3 -m unittest -v test_query_processor.py
```
