<div dir="rtl" lang="ar">

# تثبيت CompuVerse

> [English](../../INSTALL.md) | [中文](../zh-CN/INSTALL.md) | [Français](../fr-FR/INSTALL.md) | [Español](../es-ES/INSTALL.md) | [日本語](../ja-JP/INSTALL.md) | **العربية** | [Українська](../uk-UA/INSTALL.md)

## بناء الصور

جهّز بيئة البناء واضبط عملية بناء كما هو موضّح في [بناء CompuVerse بنفسك](README.md#بناء-libernt-بنفسك). ثم ابنِ الصورة التي تحتاجها من مجلد الإخراج، مثلًا ‎`output-Clang-amd64-debug`‎:

| الأمر | ينشئ | استخدمه من أجل |
|---|---|---|
| ‎`ninja liberntiso`‎ | ‎`CompuVerse.iso`‎ | تشغيل CompuVerse من صورة قرص مضغوط، أو بدء برنامج إعداد CompuVerse منها وتثبيت CompuVerse على قرص. |
| ‎`ninja liberntimg`‎ | ‎`CompuVerse.img`‎ | إقلاع قرص مثبّت عليه CompuVerse مسبقًا. يقلع عبر UEFI أو BIOS. |
| ‎`ninja liberntvhd`‎ | ‎`CompuVerse.vhd`‎، ‎`CompuVerse.vhdx`‎ | استخدام القرص المثبّت مسبقًا نفسه في الآلات الافتراضية: VHD في VirtualBox وHyper-V من الجيل الأول، وVHDX في Hyper-V من الجيل الثاني الذي لا يقبل أقراص VHD. |

يبني كل هدف أولًا كل ما يحتاجه، وتُكتب الملفات في مجلد الإخراج.

## التثبيت من قرص الإعداد

أقلع ‎`CompuVerse.iso`‎ في آلة افتراضية أو على حاسوب، واتبع تعليمات برنامج إعداد CompuVerse. يعرض برنامج الإعداد الأقراص كما يفعل برنامج إعداد Windows، ويستطيع إنشاء الأقسام وحذفها وتهيئتها وتقليصها وتوسيعها. ويثبّت CompuVerse على NTFS وينشئ قسم نظام EFI الذي يحتاجه.

## استخدام القرص المثبّت مسبقًا

لا يحتاج ‎`CompuVerse.img`‎ إلى أي إعداد. شغّله في آلة افتراضية مثل QEMU، أو اكتبه على وحدة USB أو بطاقة SD وأقلع الجهاز منها. استخدم ‎`CompuVerse.vhd`‎ للآلات الافتراضية التي تقبل أقراص VHD، و‎`CompuVerse.vhdx`‎ للآلات الافتراضية Hyper-V من الجيل الثاني، مع تعطيل الإقلاع الآمن.

يحمل القرص المثبّت مسبقًا أيضًا برنامج إعداد CompuVerse. شغّل ‎`C:\<المعمارية>\libernt.exe`‎، مثلًا ‎`C:\arm64\libernt.exe`‎، لتثبيت CompuVerse على قرص آخر من النظام قيد التشغيل.

## المساعدة

إذا حدث خطأ ما، فأبلغ عنه في [Issues](https://github.com/CompuVerse/CompuVerse/issues) مع ذكر المعمارية ونوع البناء والإيداع الذي بنيته والخطوات التي تؤدي إلى المشكلة. توجد الأدلة والملاحظات في [Wiki](https://libernt.com/wiki/)، ويمكنك سؤال الفريق على [Discord](https://discord.gg/ETvp4kxHDZ) أو [Matrix](https://matrix.to/#/#libernt:matrix.org).

</div>
