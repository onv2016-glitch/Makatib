#!/usr/bin/env bash
# يطبع مجلداً فيه نسختا html2canvas@1.4.1 و jspdf@2.5.1 (نفس ما يحمّله التطبيق من cdnjs) لاختبارات PDF والطباعة.
# الاختبارات تعيد توجيه روابط cdnjs إليهما (page.route) فلا تحتاج cdnjs. يثبّتهما من npm في /tmp مرة واحدة.
D=/tmp/mk-pdflibs
H=$D/node_modules/html2canvas/dist/html2canvas.min.js; J=$D/node_modules/jspdf/dist/jspdf.umd.min.js
[ -f "$H" ] && [ -f "$J" ] || npm install --silent --no-audit --no-fund --prefix "$D" html2canvas@1.4.1 jspdf@2.5.1 >/dev/null 2>&1
[ -f "$H" ] && [ -f "$J" ] && { echo "$D/node_modules"; exit 0; }
exit 1
