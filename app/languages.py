LANGUAGES = dict(en='English', pt='Português', es='Español', fr='Français', hi='हिन्दी', ar='العربية', zh='中文', bn='বাংলা', ru='Русский', id='Bahasa Indonesia')
AUDIO = dict(LANGUAGES, de='Deutsch', it='Italiano')
# Speech recognition and translation use one Portuguese model. The output
# voice keeps its regional code throughout the project and in the demo cache.
PORTUGUESE = {'pt-PT':'Português de Portugal', 'pt-BR':'Português do Brasil'}
TARGETS = {}
for code,name in AUDIO.items():
    if code=='pt':TARGETS.update(PORTUGUESE)
    else:TARGETS[code]=name
AUDIO_NAMES=AUDIO | PORTUGUESE

def base_language(code):
    return 'pt' if code in PORTUGUESE else code
MEDIA_FOLDERS = {
    'en': ('Uploads', 'Generated audio'),
    'pt': ('Ficheiros importados', 'Áudios gerados'),
    'pt-BR': ('Arquivos importados', 'Áudios gerados'),
    'es': ('Archivos importados', 'Audios generados'),
    'fr': ('Fichiers importés', 'Audios générés'),
    'hi': ('आयातित फ़ाइलें', 'बनाए गए ऑडियो'),
    'ar': ('الملفات المستوردة', 'الصوتيات المُنشأة'),
    'zh': ('导入的文件', '生成的音频'),
    'bn': ('আমদানি করা ফাইল', 'তৈরি করা অডিও'),
    'ru': ('Импортированные файлы', 'Созданные аудиофайлы'),
    'id': ('File yang diimpor', 'Audio yang dihasilkan'),
    'de': ('Importierte Dateien', 'Erstellte Audiodateien'),
    'it': ('File importati', 'Audio generati'),
}
SOCIAL = {'Instagram':'instagram','Facebook':'facebook','X':'twitterx','TikTok':'TikTok','Pinterest':'pinterest','LinkedIn':'linkedin','Spotify':'Spotify','WhatsApp':'whatsapp','Telegram':'telegram'}
SITE='https://AntonioFradique.net'
TUTORIAL='https://antoniofradique.net/voiceland-pdf-tutorial'
DOWNLOADS = {
    'Linux': 'https://antoniofradique.net/voiceland-linux',
    'Windows Portable': 'https://antoniofradique.net/voiceland-windows-portable',
    'Mac Universal': 'https://antoniofradique.net/voiceland-mac-universal',
    'Windows': 'https://antoniofradique.net/voiceland-windows',
}
# Columns follow the language selector order.
TABLE = """creator|Created by:|Criado por:|Creado por:|Créé par :|निर्माता:|إعداد:|作者：|নির্মাতা:|Автор:|Dibuat oleh:
products|More products at:|Mais Produtos em:|Más productos en:|Plus de produits sur :|अन्य उत्पाद:|المزيد من المنتجات على:|更多产品：|আরও পণ্য:|Другие продукты:|Produk lainnya:
folder|Saved files|Ficheiros guardados|Archivos guardados|Fichiers enregistrés|सहेजी गई फ़ाइलें|الملفات المحفوظة|已保存的文件|সংরক্ষিত ফাইল|Сохранённые файлы|File tersimpan
folder_hint|View imported files and generated audio|Ver ficheiros importados e áudios gerados|Ver archivos importados y audios generados|Voir les fichiers importés et les audios générés|आयातित फ़ाइलें और तैयार ऑडियो देखें|عرض الملفات المستوردة والصوت المُنشأ|查看导入的文件和生成的音频|আমদানি করা ফাইল ও তৈরি অডিও দেখুন|Посмотреть импортированные файлы и созданные аудиозаписи|Lihat file yang diimpor dan audio yang dibuat
copy_failed|File opened, but the local copy could not be saved.|O ficheiro abriu, mas não foi possível guardar a cópia local.|Se abrió el archivo, pero no se pudo guardar la copia local.|Fichier ouvert, mais la copie locale n’a pas pu être enregistrée.|फ़ाइल खुल गई, लेकिन स्थानीय कॉपी सहेजी नहीं जा सकी।|تم فتح الملف، لكن تعذر حفظ النسخة المحلية.|文件已打开，但无法保存本地副本。|ফাইল খোলা হয়েছে, কিন্তু স্থানীয় কপি সংরক্ষণ করা যায়নি।|Файл открыт, но не удалось сохранить локальную копию.|File dibuka, tetapi salinan lokal tidak dapat disimpan.
cleanup|Move work files to Trash on exit|Enviar ficheiros de trabalho para a Reciclagem ao sair|Enviar archivos de trabajo a la papelera al salir|Mettre les fichiers de travail à la corbeille en quittant|बंद करते समय कार्य फ़ाइलें ट्रैश में भेजें|نقل ملفات العمل إلى سلة المحذوفات عند الخروج|退出时将工作文件移至回收站|বন্ধ করার সময় কাজের ফাইল ট্র্যাশে পাঠান|Перемещать файлы в корзину при выходе|Pindahkan berkas kerja ke sampah saat keluar
cleanup_confirm|Move all media, text and subtitles in these folders to Trash on every exit, including older files and saved exports? Cloned voices and ZIP packs are kept.|Enviar para a Reciclagem os ficheiros de áudio, vídeo, texto e legendas destas pastas sempre que fechares a aplicação, incluindo os antigos e os que guardaste? As vozes clonadas e os pacotes ZIP ficam guardados.|¿Enviar a la papelera al salir todo el contenido multimedia, textos y subtítulos de estas carpetas, incluidos archivos antiguos y exportados? Se conservan las voces clonadas y los ZIP.|Mettre les fichiers multimédias, textes et sous-titres de ces dossiers à la corbeille à chaque fermeture, y compris les anciens fichiers et les exports ? Les voix clonées et les ZIP seront conservés.|हर बार बंद करने पर इन फ़ोल्डरों की पुरानी और सहेजी हुई मीडिया, टेक्स्ट और सबटाइटल फ़ाइलें भी ट्रैश में भेजें? क्लोन की गई आवाज़ें और ZIP सुरक्षित रहेंगे।|نقل ملفات الوسائط والنصوص والترجمة في هذين المجلدين إلى سلة المحذوفات عند كل خروج، بما فيها الملفات القديمة والمصدّرة؟ ستبقى الأصوات المستنسخة وملفات ZIP.|每次退出时将这些文件夹中的媒体、文本和字幕移至回收站，包括旧文件和已导出的文件？将保留克隆声音和 ZIP 包。|প্রতিবার বন্ধ করার সময় এই ফোল্ডারগুলোর পুরোনো এবং সংরক্ষিত মিডিয়া, লেখা ও সাবটাইটেল ট্র্যাশে পাঠাবেন? ক্লোন করা কণ্ঠ ও ZIP থাকবে।|При каждом выходе перемещать в корзину медиафайлы, тексты и субтитры из этих папок, включая старые и экспортированные файлы? Клонированные голоса и ZIP сохранятся.|Pindahkan media, teks, dan takarir dalam folder ini ke sampah setiap kali keluar, termasuk berkas lama dan hasil ekspor? Suara kloning dan ZIP tetap disimpan.
folder_error|Could not open the folder.|Não foi possível abrir a pasta.|No se pudo abrir la carpeta.|Impossible d’ouvrir le dossier.|फ़ोल्डर नहीं खुल सका।|تعذر فتح المجلد.|无法打开文件夹。|ফোল্ডার খোলা যায়নি।|Не удалось открыть папку.|Folder tidak dapat dibuka.
other_versions|Other versions|Outras versões|Otras versiones|Autres versions|अन्य संस्करण|إصدارات أخرى|其他版本|অন্যান্য সংস্করণ|Другие версии|Versi lainnya
tutorial|Download PDF Tutorial|Download do Tutorial em PDF|Descargar el tutorial en PDF|Télécharger le tutoriel PDF|पीडीएफ ट्यूटोरियल डाउनलोड करें|تنزيل الدليل بصيغة PDF|下载 PDF 教程|পিডিএফ টিউটোরিয়াল ডাউনলোড করুন|Скачать руководство в PDF|Unduh Tutorial PDF
title|Audio translator|Tradutor de áudio|Traductor de audio|Traduction audio|ऑडियो अनुवादक|مترجم الصوت|音频翻译|অডিও অনুবাদক|Перевод аудио|Penerjemah audio
subtitle|Translate conversations with separate voices and synchronized speech.|Traduz conversas com vozes distintas e falas sincronizadas.|Traduce conversaciones con voces distintas y sincronizadas.|Traduisez des conversations avec des voix distinctes et synchronisées.|अलग आवाज़ों और मूल समय के साथ बातचीत का अनुवाद करें।|ترجم المحادثات بأصوات مختلفة مع الحفاظ على التوقيت.|翻译对话，保留原始时间并区分不同说话人。|ভিন্ন কণ্ঠে মূল সময় বজায় রেখে কথোপকথন অনুবাদ করুন।|Перевод диалогов с разными голосами и синхронизацией.|Terjemahkan percakapan dengan suara berbeda dan waktu yang selaras.
as_is|Read as written|Ler sem traduzir|Leer sin traducir|Lire sans traduire|बिना अनुवाद पढ़ें|قراءة دون ترجمة|按原文朗读|অনুবাদ ছাড়া পড়ুন|Без перевода|Baca tanpa terjemahan
srt_hint|Select the voice language on the right. To translate subtitles, also select their original language.|Escolhe à direita o idioma da voz. Para traduzir as legendas, escolhe também o idioma de origem.|Elige el idioma de la voz a la derecha. Para traducir, selecciona también el idioma de origen.|Choisissez la langue de la voix à droite. Pour traduire, sélectionnez aussi la langue source.|दाईं ओर आवाज़ की भाषा चुनें। अनुवाद के लिए मूल भाषा भी चुनें।|اختر لغة الصوت. للترجمة، اختر أيضًا لغة النص الأصلي.|在右侧选择配音语言。需要翻译时，请同时选择源语言。|ডানদিকে কণ্ঠের ভাষা বাছুন। অনুবাদের জন্য মূল ভাষাও বাছুন।|Справа выберите язык озвучки. Для перевода укажите также исходный язык.|Pilih bahasa suara di kanan. Untuk menerjemahkan, pilih juga bahasa sumber.
src|Source language|Idioma de origem|Idioma de origen|Langue source|मूल भाषा|لغة المصدر|源语言|মূল ভাষা|Исходный язык|Bahasa sumber
dst|Translate to|Traduzir para|Traducir al|Traduire en|अनुवाद की भाषा|الترجمة إلى|目标语言|অনুবাদের ভাষা|Язык перевода|Terjemahkan ke
auto|Detect automatically|Detetar automaticamente|Detectar automáticamente|Détection automatique|अपने आप पहचानें|اكتشاف تلقائي|自动检测|স্বয়ংক্রিয় শনাক্তকরণ|Определить автоматически|Deteksi otomatis
drop|Drop an audio, video, subtitle or text file here|Arrasta para aqui um ficheiro de áudio, vídeo, legendas ou texto|Arrastra aquí un archivo de audio, vídeo, subtítulos o texto|Déposez ici un fichier audio, vidéo, de sous-titres ou de texte|ऑडियो, वीडियो, उपशीर्षक या टेक्स्ट की फ़ाइल यहाँ छोड़ें|أفلت ملف صوت أو فيديو أو ترجمة أو نص هنا|将音频、视频、字幕或文本文件拖到这里|অডিও, ভিডিও, সাবটাইটেল বা টেক্সট ফাইল এখানে টেনে আনুন|Перетащите сюда аудио, видео, файл субтитров или текстовый файл|Seret file audio, video, takarir, atau teks ke sini
write_text|Text to speech|Texto para voz|Texto a voz|Synthèse vocale|टेक्स्ट से आवाज़|تحويل النص إلى كلام|文本转语音|লেখা থেকে কণ্ঠ|Озвучить текст|Teks ke suara
text_hint|Type or paste text, then choose a voice and language. To translate, also select the source language.|Escreve ou cola o texto e escolhe a voz e o idioma. Para traduzir, indica também o idioma de origem.|Escribe o pega el texto y elige la voz y el idioma. Para traducir, indica también el idioma de origen.|Saisissez ou collez le texte, puis choisissez la voix et la langue. Pour traduire, indiquez aussi la langue source.|टेक्स्ट लिखें या पेस्ट करें और आवाज़ व भाषा चुनें। अनुवाद के लिए मूल भाषा भी चुनें।|اكتب النص أو الصقه، ثم اختر الصوت واللغة. للترجمة، اختر أيضًا لغة النص الأصلي.|输入或粘贴文本，然后选择声音和朗读语言。如需翻译，请同时选择源语言。|লেখা টাইপ করুন বা পেস্ট করুন, তারপর কণ্ঠ ও ভাষা বাছুন। অনুবাদের জন্য মূল ভাষাও বাছুন।|Введите или вставьте текст, выберите голос и язык. Для перевода укажите также исходный язык.|Ketik atau tempel teks, lalu pilih suara dan bahasa. Untuk menerjemahkan, pilih juga bahasa sumber.
edit-undo|Undo|Desfazer|Deshacer|Annuler|पूर्ववत करें|تراجع|撤销|পূর্বাবস্থায় ফেরান|Отменить|Urungkan
edit-redo|Redo|Refazer|Rehacer|Rétablir|फिर से करें|إعادة|重做|আবার করুন|Повторить|Ulangi
edit-cut|Cut|Cortar|Cortar|Couper|काटें|قص|剪切|কাটুন|Вырезать|Potong
edit-copy|Copy|Copiar|Copiar|Copier|कॉपी करें|نسخ|复制|কপি করুন|Копировать|Salin
edit-paste|Paste|Colar|Pegar|Coller|पेस्ट करें|لصق|粘贴|পেস্ট করুন|Вставить|Tempel
edit-delete|Delete|Eliminar|Eliminar|Supprimer|हटाएँ|حذف|删除|মুছুন|Удалить|Hapus
select-all|Select all|Selecionar tudo|Seleccionar todo|Tout sélectionner|सभी चुनें|تحديد الكل|全选|সব নির্বাচন করুন|Выделить всё|Pilih semua
text_placeholder|Type or paste your text here…|Escreve ou cola aqui o teu texto…|Escribe o pega aquí tu texto…|Saisissez ou collez votre texte ici…|यहाँ अपना टेक्स्ट लिखें या पेस्ट करें…|اكتب النص هنا أو الصقه…|在此输入或粘贴文本…|এখানে আপনার লেখা টাইপ করুন বা পেস্ট করুন…|Введите или вставьте текст…|Ketik atau tempel teks di sini…
text_invalid|Enter some readable text or open a valid .txt file.|Introduz texto legível ou abre um ficheiro .txt válido.|Introduce texto legible o abre un archivo .txt válido.|Saisissez un texte lisible ou ouvrez un fichier .txt valide.|पढ़ा जा सकने वाला टेक्स्ट लिखें या कोई मान्य .txt फ़ाइल खोलें।|أدخل نصًا مقروءًا أو افتح ملفًا صالحًا بصيغة ‎.txt‏.|请输入可读的文本或打开有效的 .txt 文件。|পাঠযোগ্য লেখা দিন অথবা একটি বৈধ .txt ফাইল খুলুন।|Введите читаемый текст или откройте корректный файл .txt.|Masukkan teks yang dapat dibaca atau buka file .txt yang valid.
text_line_error|Each line must contain 1–550 characters, including at least one letter or number.|Cada linha deve ter entre 1 e 550 caracteres e incluir pelo menos uma letra ou um número.|Cada línea debe tener entre 1 y 550 caracteres e incluir al menos una letra o un número.|Chaque ligne doit compter de 1 à 550 caractères et contenir au moins une lettre ou un chiffre.|हर पंक्ति में 1 से 550 अक्षर होने चाहिए, जिनमें कम से कम एक वर्ण या अंक हो।|يجب أن يتراوح طول كل سطر بين محرف واحد و550 محرفًا وأن يتضمن حرفًا أو رقمًا واحدًا على الأقل.|每行应有 1 至 550 个字符，且至少包含一个文字字符或数字。|প্রতিটি লাইনে ১ থেকে ৫৫০টি অক্ষর থাকতে হবে, যার মধ্যে অন্তত একটি বর্ণ বা সংখ্যা থাকতে হবে।|В каждой строке должно быть от 1 до 550 символов, включая хотя бы одну букву или цифру.|Setiap baris harus berisi 1 hingga 550 karakter, termasuk setidaknya satu huruf atau angka.
text_edit|Edit text|Editar texto|Editar texto|Modifier le texte|टेक्स्ट संपादित करें|تعديل النص|编辑文本|লেখা সম্পাদনা করুন|Изменить текст|Edit teks
text_ready|Generate audio to see the timing of each sentence.|Gera o áudio para veres os tempos de cada frase.|Genera el audio para ver los tiempos de cada frase.|Générez l’audio pour voir le minutage de chaque phrase.|हर वाक्य का समय देखने के लिए ऑडियो बनाएँ।|أنشئ الصوت لعرض توقيت كل جملة.|生成音频后即可查看每句话的起止时间。|প্রতিটি বাক্যের সময় দেখতে অডিও তৈরি করুন।|Создайте аудио, чтобы увидеть время начала и конца каждой фразы.|Buat audio untuk melihat waktu mulai dan akhir setiap kalimat.
text_review|Review text|Rever texto|Revisar texto|Vérifier le texte|टेक्स्ट जाँचें|مراجعة النص|检查文本|লেখা যাচাই করুন|Проверить текст|Tinjau teks
text_voice|Voice language|Idioma da voz|Idioma de la voz|Langue de la voix|आवाज़ की भाषा|لغة الصوت|朗读语言|কণ্ঠের ভাষা|Язык озвучки|Bahasa suara
open|Open file|Abrir ficheiro|Abrir archivo|Ouvrir un fichier|फ़ाइल खोलें|فتح ملف|打开文件|ফাইল খুলুন|Открыть файл|Buka berkas
record|Record|Gravar|Grabar|Enregistrer|रिकॉर्ड करें|تسجيل|录音|রেকর্ড করুন|Запись|Rekam
stop|Stop|Parar|Parar|Arrêter|रोकें|إيقاف|停止|থামুন|Стоп|Berhenti
play|Listen|Ouvir|Escuchar|Écouter|सुनें|استماع|播放|শুনুন|Слушать|Dengarkan
demo|Try a sample conversation|Usar conversa de exemplo|Probar una conversación|Essayer un exemple|नमूना बातचीत आज़माएँ|تجربة محادثة نموذجية|试用示例对话|নমুনা কথোপকথন শুনুন|Попробовать пример|Coba percakapan contoh
local|Files stay on this computer|Os ficheiros ficam neste computador|Los archivos se quedan en este equipo|Vos fichiers restent sur cet ordinateur|फ़ाइलें इसी कंप्यूटर पर रहती हैं|تبقى الملفات على هذا الجهاز|文件仅保存在本机|ফাইল এই কম্পিউটারেই থাকে|Файлы остаются на компьютере|Berkas tetap di komputer ini
translate|Translate audio|Traduzir áudio|Traducir audio|Traduire l’audio|ऑडियो अनुवाद करें|ترجمة الصوت|翻译音频|অডিও অনুবাদ করুন|Перевести аудио|Terjemahkan audio
busy|Processing locally…|A processar localmente…|Procesando localmente…|Traitement local…|प्रोसेस हो रहा है…|جارٍ المعالجة محليًا…|正在本地处理…|স্থানীয়ভাবে প্রক্রিয়া চলছে…|Обработка на компьютере…|Memproses secara lokal…
back|Back|Voltar|Volver|Retour|वापस|رجوع|返回|ফিরুন|Назад|Kembali
review|Edit audio and text|Editar áudio e texto|Editar audio y texto|Modifier l’audio et le texte|ऑडियो और टेक्स्ट संपादित करें|تعديل الصوت والنص|编辑音频和文本|অডিও ও লেখা সম্পাদনা|Редактор звука и текста|Edit audio dan teks
srt_actions|View subtitle and audio options|Ver opções de legendas e áudio|Ver opciones de subtítulos y audio|Voir les options de sous-titres et d’audio|सबटाइटल और ऑडियो के विकल्प देखें|عرض خيارات الترجمة والصوت|查看字幕和音频选项|সাবটাইটেল ও অডিওর বিকল্প দেখুন|Параметры субтитров и аудио|Lihat opsi takarir dan audio
dark_theme|Dark theme|Tema escuro|Tema oscuro|Thème sombre|गहरी थीम|المظهر الداكن|深色主题|ডার্ক থিম|Тёмная тема|Tema gelap
light_theme|Light theme|Tema claro|Tema claro|Thème clair|हल्की थीम|المظهر الفاتح|浅色主题|লাইট থিম|Светлая тема|Tema terang
person|Speaker|Pessoa|Persona|Locuteur|वक्ता|المتحدث|说话人|বক্তা|Диктор|Pembicara
add|Add speaker|Adicionar pessoa|Añadir persona|Ajouter une voix|वक्ता जोड़ें|إضافة متحدث|添加说话人|বক্তা যোগ করুন|Добавить диктора|Tambah pembicara
female|Female|Feminina|Femenina|Féminine|महिला|أنثى|女声|নারী|Женский|Perempuan
male|Male|Masculina|Masculina|Masculine|पुरुष|ذكر|男声|পুরুষ|Мужской|Laki-laki
voice|Voice|Voz|Voz|Voix|आवाज़|صوت|声音|কণ্ঠ|Голос|Suara
start|Start (s)|Início (s)|Inicio (s)|Début (s)|आरंभ (से.)|البداية (ث)|开始（秒）|শুরু (সে.)|Начало (с)|Mulai (d)
end|End (s)|Fim (s)|Fin (s)|Fin (s)|अंत (से.)|النهاية (ث)|结束（秒）|শেষ (সে.)|Конец (с)|Akhir (d)
original|Original|Original|Original|Original|मूल|الأصل|原文|মূল|Оригинал|Asli
translation|Translation|Tradução|Traducción|Traduction|अनुवाद|الترجمة|译文|অনুবাদ|Перевод|Terjemahan
split|Split|Dividir|Dividir|Diviser|विभाजित करें|تقسيم|拆分|বিভক্ত করুন|Разделить|Pisahkan
merge|Merge with previous|Juntar à anterior|Unir al anterior|Fusionner avec le précédent|पिछले से जोड़ें|الدمج مع السابق|与上一段合并|আগেরটির সাথে মেশান|Объединить с предыдущим|Gabung dengan sebelumnya
generate|Generate audio|Gerar áudio|Generar audio|Générer l’audio|ऑडियो बनाएँ|إنشاء الصوت|生成音频|অডিও তৈরি করুন|Создать аудио|Buat audio
classic|Classic voices|Vozes clássicas|Voces clásicas|Voix classiques|क्लासिक आवाज़ें|أصوات كلاسيكية|经典声音|ক্লাসিক কণ্ঠ|Классические голоса|Suara klasik
expressive|Character voices|Vozes de personagem|Voces de personajes|Voix de personnages|पात्रों की आवाज़ें|أصوات الشخصيات|角色声音|চরিত্রের কণ্ঠ|Голоса персонажей|Suara karakter
child|Child|Infantil|Infantil|Enfant|बच्चा|طفولي|儿童|শিশু|Детский|Anak
senior|Senior|Sénior|Mayor|Senior|वरिष्ठ|مسن|老年|প্রবীণ|Пожилой|Lansia
elder|Elder|Ancião|Anciano|Ancien|बुज़ुर्ग|شيخ|长者|বৃদ্ধ|Старец|Sesepuh
deep|Deep|Grave|Grave|Grave|गहरी|عميق|低沉|গভীর|Низкий|Berat
high|High|Aguda|Aguda|Aiguë|ऊँची|حاد|高音|তীক্ষ্ণ|Высокий|Tinggi
soft|Soft|Suave|Suave|Douce|कोमल|ناعم|轻柔|কোমল|Мягкий|Lembut
warm|Warm|Quente|Cálida|Chaleureuse|मधुर|دافئ|温暖|উষ্ণ|Тёплый|Hangat
pick_voice|Choose voice|Escolher voz|Elegir voz|Choisir la voix|आवाज़ चुनें|اختر الصوت|选择声音|কণ্ঠ বাছুন|Выбрать голос|Pilih suara
use_voice|Use voice|Usar voz|Usar voz|Utiliser la voix|आवाज़ इस्तेमाल करें|استخدم الصوت|使用声音|কণ্ঠ ব্যবহার করুন|Выбрать|Gunakan suara
sample|Demo|Demo|Demo|Démo|डेमो|مثال|试听|নমুনা|Демо|Demo
view_text|View text|Ver texto|Ver texto|Voir le texte|टेक्स्ट देखें|عرض النص|查看文本|লেখা দেখুন|Показать текст|Lihat teks
transcript|Transcript|Transcrição|Transcripción|Transcription|प्रतिलिपि|النص|文稿|প্রতিলিপি|Текст|Transkrip
plain|Plain text|Texto simples|Texto sin formato|Texte brut|सादा टेक्स्ट|نص عادي|纯文本|সাধারণ লেখা|Обычный текст|Teks biasa
captions|Subtitles|Legendas|Subtítulos|Sous-titres|उपशीर्षक|ترجمة موقّتة|字幕|সাবটাইটেল|Субтитры|Takarir
text_format|Text with audio|Texto ao gerar áudio|Texto al generar audio|Texte avec l’audio|ऑडियो के साथ टेक्स्ट|نص مع الصوت|生成音频时的文本|অডিওর সঙ্গে লেখা|Текст к аудио|Teks dengan audio
audio_only|Audio only|Só áudio|Solo audio|Audio seul|केवल ऑडियो|صوت فقط|仅音频|শুধু অডিও|Только аудио|Audio saja
copy|Copy text|Copiar texto|Copiar texto|Copier le texte|टेक्स्ट कॉपी करें|نسخ النص|复制文本|লেখা কপি করুন|Копировать текст|Salin teks
copied|Copied|Copiado|Copiado|Copié|कॉपी किया|تم النسخ|已复制|কপি হয়েছে|Скопировано|Disalin
pause|Pause|Pausa|Pausa|Pause|विराम दें|إيقاف مؤقت|暂停|বিরতি|Пауза|Jeda
resume|Resume|Retomar|Reanudar|Reprendre|जारी रखें|استئناف|继续|চালিয়ে যান|Продолжить|Lanjutkan
prev_cue|Previous subtitle|Legenda anterior|Subtítulo anterior|Sous-titre précédent|पिछला उपशीर्षक|الترجمة السابقة|上一条字幕|আগের সাবটাইটেল|Предыдущая реплика|Takarir sebelumnya
next_cue|Next subtitle|Legenda seguinte|Subtítulo siguiente|Sous-titre suivant|अगला उपशीर्षक|الترجمة التالية|下一条字幕|পরের সাবটাইটেল|Следующая реплика|Takarir berikutnya
skip_gaps|Skip gaps|Saltar intervalos|Saltar pausas|Ignorer les pauses|अंतराल छोड़ें|تخطي الفواصل|跳过间隔|বিরতি এড়িয়ে যান|Пропускать паузы|Lewati jeda
jump|Click a timestamp to listen from there.|Clica num tempo para ouvir a partir daí.|Pulsa un tiempo para escuchar desde ahí.|Cliquez sur un minutage pour écouter à partir de là.|सुनने के लिए समय पर क्लिक करें।|انقر على التوقيت للاستماع من هناك.|点击时间即可从该处播放。|সেই সময় থেকে শুনতে ক্লিক করুন।|Нажмите на время для воспроизведения.|Klik waktu untuk mendengarkan dari sana.
import_copy|Imported files are copied to|Os ficheiros importados são copiados para|Los archivos se copian en|Les fichiers sont copiés dans|फ़ाइलों की कॉपी यहाँ रखी जाती है|تُنسخ الملفات إلى|导入文件将复制到|ফাইলের কপি রাখা হয়|Файлы копируются в|File disalin ke
save|Save|Guardar|Guardar|Enregistrer|सहेजें|حفظ|保存|সংরক্ষণ|Сохранить|Simpan
invalid|Check the text and times.|Verifica o texto e os tempos.|Revisa el texto y los tiempos.|Vérifiez le texte et les temps.|पाठ और समय जाँचें।|تحقق من النص والتوقيت.|请检查文本和时间。|লেখা ও সময় দেখুন।|Проверьте текст и время.|Periksa teks dan waktu.
error|Could not process the file. Check the format, sound and duration.|Não foi possível processar o ficheiro. Verifica o formato, o som e a duração.|Comprueba el formato, el sonido y la duración.|Vérifiez le format, le son et la durée.|फ़ॉर्मेट, आवाज़ और अवधि जाँचें।|تحقق من التنسيق والصوت والمدة.|请检查文件格式、声音和时长。|ফরম্যাট, শব্দ ও দৈর্ঘ্য পরীক্ষা করুন।|Проверьте формат, звук и длительность.|Periksa format, suara, dan durasi.
fast|Accelerated segments|Falas aceleradas|Frases aceleradas|Passages accélérés|तेज़ किए गए भाग|مقاطع مسرعة|加速片段|দ্রুত করা অংশ|Ускоренные фразы|Segmen dipercepat
menu|Menu|Menu|Menú|Menu|मेनू|القائمة|菜单|মেনু|Меню|Menu
same|Same language. Choose another target to translate.|Mesmo idioma. Escolhe outro destino para traduzir.|Mismo idioma. Cambia el destino para traducir.|Même langue. Changez la langue cible.|दूसरी लक्ष्य भाषा चुनें।|اختر لغة هدف مختلفة.|请选择不同的目标语言。|অন্য ভাষা বেছে নিন।|Выберите другой язык перевода.|Pilih bahasa tujuan lain."""
MESSAGES = {lang:{} for lang in LANGUAGES}
for line in TABLE.splitlines():
    key,*values=line.split('|')
    for lang,value in zip(LANGUAGES,values,strict=True):
        MESSAGES[lang][key]=value

UPDATE_TEXT = """app_available|Voiceland {version} is available|Voiceland {version} disponível|Voiceland {version} disponible|Voiceland {version} est disponible|Voiceland {version} उपलब्ध है|يتوفر Voiceland {version}|Voiceland {version} 已发布|Voiceland {version} উপলব্ধ|Доступна Voiceland {version}|Voiceland {version} tersedia
app_update|Update Voiceland|Atualizar Voiceland|Actualizar Voiceland|Mettre à jour Voiceland|Voiceland अपडेट करें|تحديث Voiceland|更新 Voiceland|Voiceland আপডেট করুন|Обновить Voiceland|Perbarui Voiceland
app_updating|Updating Voiceland…|A atualizar a Voiceland…|Actualizando Voiceland…|Mise à jour de Voiceland…|Voiceland अपडेट हो रहा है…|جارٍ تحديث Voiceland…|正在更新 Voiceland…|Voiceland আপডেট হচ্ছে…|Обновление Voiceland…|Memperbarui Voiceland…
restart_now|Restart now|Reiniciar agora|Reiniciar ahora|Redémarrer|अभी पुनः शुरू करें|إعادة التشغيل الآن|立即重启|এখনই পুনরায় চালু করুন|Перезапустить|Mulai ulang
restart_confirm|Restart Voiceland? Unsaved work will be lost.|Reiniciar a Voiceland? Vais perder o trabalho que ainda não guardaste.|¿Reiniciar Voiceland? Se perderán los cambios sin guardar.|Redémarrer Voiceland ? Le travail non enregistré sera perdu.|Voiceland पुनः शुरू करें? सहेजा न गया काम मिट जाएगा।|هل تريد إعادة تشغيل Voiceland؟ ستفقد العمل غير المحفوظ.|重启 Voiceland？未保存的工作将丢失。|Voiceland আবার চালু করবেন? অসংরক্ষিত কাজ হারিয়ে যাবে।|Перезапустить Voiceland? Несохранённые изменения будут потеряны.|Mulai ulang Voiceland? Pekerjaan yang belum disimpan akan hilang.
update|Update|Atualizar|Actualizar|Mettre à jour|अपडेट करें|تحديث|更新|আপডেট করুন|Обновить|Perbarui
later|Later|Mais tarde|Más tarde|Plus tard|बाद में|لاحقًا|稍后|পরে|Позже|Nanti
available|Click Update to install compatible component updates.|Clica em Atualizar para instalar as novas versões compatíveis.|Pulsa Actualizar para instalar las nuevas versiones compatibles.|Cliquez sur Mettre à jour pour installer les versions compatibles.|संगत संस्करण स्थापित करने के लिए अपडेट करें पर क्लिक करें।|انقر على تحديث لتثبيت الإصدارات المتوافقة.|点击“更新”安装兼容的新版本。|সামঞ্জস্যপূর্ণ সংস্করণ ইনস্টল করতে আপডেট করুন ক্লিক করুন।|Нажмите «Обновить» для установки совместимых версий.|Klik Perbarui untuk memasang versi yang kompatibel.
updating|Updating components…|A atualizar componentes…|Actualizando componentes…|Mise à jour des composants…|अपडेट हो रहा है…|جارٍ تحديث المكونات…|正在更新组件…|আপডেট হচ্ছে…|Обновление компонентов…|Memperbarui komponen…
restart|Updated. Reopen Voiceland to use the new versions.|Atualização concluída. Volta a abrir a Voiceland para usar as novas versões.|Actualización completada. Vuelve a abrir Voiceland.|Mise à jour terminée. Rouvrez Voiceland.|अपडेट हो गया। Voiceland फिर से खोलें।|تم التحديث. أعد فتح Voiceland.|更新完成。请重新打开 Voiceland。|আপডেট হয়েছে। Voiceland আবার খুলুন।|Обновлено. Откройте Voiceland заново.|Pembaruan selesai. Buka kembali Voiceland.
update_error|Update failed. Your current version is still available.|A atualização falhou. Podes continuar a usar a versão atual.|Error de actualización. Puedes usar la versión actual.|Échec de la mise à jour. La version actuelle reste disponible.|अपडेट विफल। वर्तमान संस्करण उपलब्ध है।|تعذر التحديث. الإصدار الحالي متاح.|更新失败，仍可使用当前版本。|আপডেট ব্যর্থ হয়েছে। বর্তমান সংস্করণ ব্যবহার করুন।|Обновление не удалось. Доступна текущая версия.|Pembaruan gagal. Versi saat ini masih tersedia."""
for line in UPDATE_TEXT.splitlines():
    key,*values=line.split('|')
    for lang,value in zip(LANGUAGES,values,strict=True):
        MESSAGES[lang][key]=value

INPUT_TEXT = """input|Audio input|Entrada de áudio|Entrada de audio|Entrée audio|ऑडियो इनपुट|مدخل الصوت|音频输入|অডিও ইনপুট|Аудиовход|Input audio
scan|Looking for microphones…|A procurar microfones…|Buscando micrófonos…|Recherche de microphones…|माइक्रोफ़ोन खोज रहे हैं…|جارٍ البحث عن ميكروفونات…|正在查找麦克风…|মাইক্রোফোন খোঁজা হচ্ছে…|Поиск микрофонов…|Mencari mikrofon…
select_input|Choose an input and click Record.|Escolhe uma entrada e clica em Gravar.|Elige una entrada y pulsa Grabar.|Choisissez une entrée et cliquez sur Enregistrer.|इनपुट चुनें और रिकॉर्ड करें पर क्लिक करें।|اختر مدخلاً واضغط على تسجيل.|选择输入设备，然后点击录音。|ইনপুট বেছে নিয়ে রেকর্ড করুন চাপুন।|Выберите источник и нажмите «Запись».|Pilih input dan klik Rekam.
rescan|Refresh|Voltar a procurar|Actualizar|Actualiser|फिर खोजें|تحديث|刷新|আবার খুঁজুন|Обновить|Cari lagi
sound|Sound settings|Definições de som|Configuración de sonido|Paramètres audio|ध्वनि सेटिंग|إعدادات الصوت|声音设置|সাউন্ড সেটিংস|Параметры звука|Pengaturan suara
privacy|Microphone access|Acesso ao microfone|Acceso al micrófono|Accès au microphone|माइक्रोफ़ोन की अनुमति|الوصول إلى الميكروفون|麦克风权限|মাইক্রোফোনের অনুমতি|Доступ к микрофону|Akses mikrofon
no_input|No audio input detected. Connect or enable a microphone, then click Refresh.|Não foi detetada nenhuma entrada de áudio. Liga ou ativa um microfone e clica em Voltar a procurar.|No se detectó ninguna entrada de audio. Conecta o activa un micrófono y pulsa Actualizar.|Aucune entrée audio détectée. Branchez ou activez un microphone, puis cliquez sur Actualiser.|ऑडियो इनपुट नहीं मिला। माइक्रोफ़ोन जोड़ें या चालू करें और फिर खोजें।|لم يتم العثور على مدخل صوت. وصّل ميكروفونًا أو فعّله ثم اضغط على تحديث.|未检测到音频输入。请连接或启用麦克风，然后点击刷新。|কোনো অডিও ইনপুট পাওয়া যায়নি। মাইক্রোফোন সংযুক্ত বা চালু করে আবার খুঁজুন।|Аудиовход не обнаружен. Подключите или включите микрофон и нажмите «Обновить».|Input audio tidak ditemukan. Sambungkan atau aktifkan mikrofon, lalu klik Cari lagi.
input_error|Cannot open this input. Check microphone access, close other apps using it or select another input.|Não foi possível abrir esta entrada. Verifica o acesso ao microfone, fecha outras aplicações que o estejam a usar ou escolhe outra entrada.|No se puede abrir esta entrada. Revisa los permisos del micrófono, cierra las aplicaciones que lo usan o elige otra entrada.|Impossible d’ouvrir cette entrée. Vérifiez les autorisations du microphone, fermez les applications qui l’utilisent ou changez d’entrée.|इनपुट नहीं खुला। माइक्रोफ़ोन की अनुमति जाँचें, इसका उपयोग करने वाले ऐप बंद करें या दूसरा इनपुट चुनें।|تعذر فتح المدخل. تحقق من إذن الميكروفون أو أغلق التطبيقات التي تستخدمه أو اختر مدخلاً آخر.|无法打开此输入。请检查麦克风权限，关闭占用麦克风的应用或选择其他输入。|ইনপুট চালু করা যায়নি। মাইক্রোফোনের অনুমতি দেখুন, এটি ব্যবহার করা অ্যাপ বন্ধ করুন বা অন্য ইনপুট বাছুন।|Не удаётся открыть вход. Проверьте доступ к микрофону, закройте использующие его приложения или выберите другой вход.|Input tidak dapat dibuka. Periksa izin mikrofon, tutup aplikasi yang menggunakannya atau pilih input lain.
lost|The input stopped sending audio. Reconnect it and try again.|A entrada deixou de enviar áudio. Volta a ligá-la e tenta novamente.|La entrada dejó de enviar audio. Vuelve a conectarla e inténtalo de nuevo.|Le signal audio a été interrompu. Rebranchez le périphérique et réessayez.|ऑडियो इनपुट रुक गया। फिर से जोड़कर कोशिश करें।|توقف الصوت. أعد توصيل المدخل وحاول مجددًا.|音频输入已中断。请重新连接并重试。|অডিও ইনপুট বন্ধ হয়েছে। আবার সংযোগ দিয়ে চেষ্টা করুন।|Подача звука прекратилась. Подключите устройство заново и повторите попытку.|Input audio terputus. Sambungkan kembali dan coba lagi.
silent|No sound recorded. Check the input and make sure the microphone is not muted.|Não foi gravado som. Verifica a entrada e se o microfone está em silêncio.|No se grabó sonido. Comprueba la entrada y si el micrófono está silenciado.|Aucun son enregistré. Vérifiez l’entrée et si le microphone est coupé.|आवाज़ रिकॉर्ड नहीं हुई। इनपुट जाँचें और माइक्रोफ़ोन अनम्यूट करें।|لم يُسجَّل صوت. تحقق من المدخل وتأكد أن الميكروفون غير مكتوم.|没有录到声音。请检查输入并确认麦克风未静音。|শব্দ রেকর্ড হয়নি। ইনপুট দেখুন এবং মাইক্রোফোন আনমিউট করুন।|Звук не записан. Проверьте вход и убедитесь, что микрофон не выключен.|Suara tidak terekam. Periksa input dan pastikan mikrofon tidak dibisukan.
short|Record for at least half a second.|Grava pelo menos meio segundo.|Graba al menos medio segundo.|Enregistrez au moins une demi-seconde.|कम से कम आधा सेकंड रिकॉर्ड करें।|سجّل نصف ثانية على الأقل.|请至少录制半秒。|অন্তত আধা সেকেন্ড রেকর্ড করুন।|Запишите хотя бы полсекунды.|Rekam setidaknya setengah detik."""
for line in INPUT_TEXT.splitlines():
    key,*values=line.split('|')
    for lang,value in zip(LANGUAGES,values,strict=True):
        MESSAGES[lang][key]=value

CLONE_TEXT="""clone|Clone voice|Clonar voz|Clonar voz|Cloner une voix|आवाज़ की नकल|استنساخ صوت|克隆声音|কণ্ঠ ক্লোন|Клонировать голос|Klon suara
mine|My voices|As minhas vozes|Mis voces|Mes voix|मेरी आवाज़ें|أصواتي|我的声音|আমার কণ্ঠ|Мои голоса|Suara saya
reference|Use 10–30 seconds of clear speech from one person, without music.|Usa 10 a 30 segundos de fala clara de uma única pessoa, sem música.|Usa de 10 a 30 segundos de una sola voz clara sin música.|Utilisez 10 à 30 secondes de parole claire d’une seule personne, sans musique.|बिना संगीत के एक व्यक्ति की 10–30 सेकंड की साफ़ आवाज़ चुनें।|استخدم من 10 إلى 30 ثانية من كلام واضح لشخص واحد دون موسيقى.|请使用单人清晰说话的 10 至 30 秒音频，不含音乐。|গান ছাড়া একজনের ১০–৩০ সেকেন্ডের স্পষ্ট কণ্ঠ ব্যবহার করুন।|Используйте 10–30 секунд чёткой речи одного человека без музыки.|Gunakan 10–30 detik suara jelas dari satu orang tanpa musik.
current|Use open audio|Usar áudio aberto|Usar audio abierto|Utiliser l’audio ouvert|खुला ऑडियो लें|استخدم الصوت المفتوح|使用当前音频|খোলা অডিও নিন|Взять открытое аудио|Gunakan audio terbuka
consent|This is my voice or I have permission to clone it.|É a minha voz ou tenho autorização para a clonar.|Es mi voz o tengo permiso para clonarla.|C’est ma voix ou j’ai l’autorisation de la cloner.|यह मेरी आवाज़ है या मुझे इसकी नकल की अनुमति है।|هذا صوتي أو لدي إذن باستنساخه.|这是我的声音，或我已获得克隆许可。|এটি আমার কণ্ঠ অথবা ক্লোনের অনুমতি আছে।|Это мой голос или у меня есть разрешение на клонирование.|Ini suara saya atau saya diizinkan untuk mengklonnya.
voice_name|Voice name|Nome da voz|Nombre de la voz|Nom de la voix|आवाज़ का नाम|اسم الصوت|声音名称|কণ্ঠের নাম|Название голоса|Nama suara
remove_voice|Delete voice|Apagar voz|Eliminar voz|Supprimer la voix|आवाज़ हटाएँ|حذف الصوت|删除声音|কণ্ঠ মুছুন|Удалить голос|Hapus suara
create_voice|Create voice|Criar voz|Crear voz|Créer la voix|आवाज़ बनाएँ|إنشاء الصوت|创建声音|কণ্ঠ তৈরি করুন|Создать голос|Buat suara
local_voice|Voice profiles stay on this device. Choose them in the editor.|Os perfis de voz ficam neste dispositivo. Escolhe-os no editor.|Los perfiles se guardan en este dispositivo.|Les profils restent sur cet appareil.|प्रोफ़ाइल इस डिवाइस पर रहती हैं।|تبقى ملفات الصوت التعريفية على هذا الجهاز.|声音配置保存在本机。|কণ্ঠের প্রোফাইল এই ডিভাইসে থাকে।|Профили хранятся на этом устройстве.|Profil suara tetap di perangkat ini.
sample_error|Use a different sample with at least 3 seconds of clear speech.|Usa outra amostra com pelo menos 3 segundos de fala clara.|Usa otra muestra con al menos 3 segundos de voz clara.|Utilisez un autre extrait avec au moins 3 secondes de parole claire.|कम से कम 3 सेकंड की साफ़ आवाज़ वाला दूसरा नमूना लें।|اختر عينة أخرى بها 3 ثوانٍ على الأقل من الكلام الواضح.|请换用至少 3 秒的清晰语音。|অন্তত ৩ সেকেন্ডের স্পষ্ট কণ্ঠের নমুনা দিন।|Выберите другой образец с чёткой речью не короче 3 секунд.|Gunakan sampel lain dengan setidaknya 3 detik ucapan jelas.
voice_download|First use downloads OpenVoice (161 MB).|A primeira utilização descarrega o OpenVoice (161 MB).|El primer uso descarga OpenVoice (161 MB).|Le premier usage télécharge OpenVoice (161 Mo).|पहली बार OpenVoice (161 MB) डाउनलोड होगा।|يتم تنزيل OpenVoice عند أول استخدام (161 ميغابايت).|首次使用会下载 OpenVoice (161 MB)。|প্রথমবার OpenVoice (১৬১ এমবি) ডাউনলোড হবে।|При первом запуске загрузится OpenVoice (161 МБ).|Penggunaan pertama mengunduh OpenVoice (161 MB).
voice_error|Check your connection, storage and write permissions, then try again.|Verifica a ligação, o espaço livre e as permissões de escrita. Tenta novamente.|Revisa la conexión, el espacio y los permisos de escritura e inténtalo de nuevo.|Vérifiez la connexion, l’espace libre et les droits d’écriture, puis réessayez.|कनेक्शन, खाली जगह और लिखने की अनुमति जाँचें और फिर कोशिश करें।|تحقق من الاتصال ومساحة التخزين وأذونات الكتابة ثم أعد المحاولة.|请检查网络连接、空间和写入权限后重试。|সংযোগ, খালি জায়গা ও লেখার অনুমতি দেখে আবার চেষ্টা করুন।|Проверьте соединение, свободное место и права на запись и повторите попытку.|Periksa koneksi, ruang kosong dan izin tulis, lalu coba lagi.
duplicate|Choose a different name.|Escolhe outro nome.|Elige otro nombre.|Choisissez un autre nom.|दूसरा नाम चुनें।|اختر اسمًا آخر.|请使用其他名称。|অন্য নাম বাছুন।|Выберите другое имя.|Pilih nama lain."""
for line in CLONE_TEXT.splitlines():
    key,*values=line.split('|')
    for lang,value in zip(LANGUAGES,values,strict=True):
        MESSAGES[lang][key]=value

PREVIEW=dict(
    en='Hello! You can use my voice in Voiceland.',
    pt='Olá! Podes usar a minha voz no Voiceland.',
    es='¡Hola! Puedes usar mi voz en Voiceland.',
    fr='Bonjour ! Tu peux utiliser ma voix dans Voiceland.',
    hi='नमस्ते! आप Voiceland में मेरी आवाज़ इस्तेमाल कर सकते हैं।',
    ar='مرحبًا! يمكنك استخدام صوتي في Voiceland.',
    zh='你好！你可以在 Voiceland 中使用我的声音。',
    bn='হ্যালো! আপনি Voiceland-এ আমার কণ্ঠ ব্যবহার করতে পারেন।',
    ru='Привет! Ты можешь использовать мой голос в Voiceland.',
    id='Halo! Kamu bisa menggunakan suara saya di Voiceland.',
    de='Hallo! Du kannst meine Stimme in Voiceland verwenden.',
    it='Ciao! Puoi usare la mia voce in Voiceland.')
PREVIEW['pt-PT']=PREVIEW['pt']
PREVIEW['pt-BR']='Olá! Você pode usar a minha voz no Voiceland.'

# Guide the local phonemizer only for the demo. Never rewrite a user's text.
_BRAND_SOUND={'pt-PT':'Vóiss Lande','es':'Voisland','de':'Voice Land',
              'fr':'Voïsslande','it':'Voissland','id':'Voisland',
              'zh':'沃伊斯兰德','ru':'Войслэнд','hi':'वॉइसलैंड',
              'bn':'ভয়েসল্যান্ড','ar':'فويس لاند'}

def spoken_preview(lang):
    return PREVIEW[lang].replace('Voiceland',_BRAND_SOUND.get(lang,'Voiceland'))

SYNTHESIS_TEXT="""unfinished|Could not finish this line. Shorten it or switch off High fidelity.|Não foi possível terminar esta fala. Encurta-a ou desativa Alta fidelidade.|No se pudo completar la frase. Acórtala o desactiva Alta fidelidad.|Phrase inachevée. Raccourcissez-la ou désactivez Haute fidélité.|वाक्य पूरा नहीं हो सका। इसे छोटा करें या उच्च गुणवत्ता बंद करें।|تعذر إكمال العبارة. اختصرها أو أوقف الدقة العالية.|无法合成完整语句。请缩短文本或关闭高保真。|বাক্য সম্পূর্ণ হয়নি। এটি ছোট করুন বা উচ্চ মান বন্ধ করুন।|Не удалось завершить фразу. Сократите её или отключите высокую точность.|Kalimat tidak selesai. Persingkat atau nonaktifkan fidelitas tinggi.
speed|Speed|Velocidade|Velocidad|Vitesse|गति|السرعة|语速|গতি|Скорость|Kecepatan
pitch|Pitch|Tom|Tono|Hauteur|सुर|طبقة الصوت|音高|স্বর|Тон|Nada
reset|Reset|Repor|Restablecer|Réinitialiser|रीसेट|إعادة الضبط|重置|রিসেট|Сбросить|Atur ulang
pitch_unit|semitones|semitons|semitonos|demi-tons|सेमीटोन|أنصاف نغمات|半音|সেমিটোন|полутонов|semiton
speed_hint|Speed changes the audio duration and the timing of exported subtitles. Keep 1× for the original timing. Pitch raises or lowers the voice in semitones without changing the timing.|A velocidade altera a duração do áudio e os tempos das legendas exportadas. Mantém 1× para conservar os tempos originais. Ajusta o tom em semitons para tornar a voz mais aguda ou mais grave sem alterar os tempos.|La velocidad cambia la duración del audio y los tiempos de los subtítulos exportados. Mantén 1× para conservar los tiempos originales. El tono permite subir o bajar la voz en semitonos sin cambiar los tiempos.|La vitesse modifie la durée de l’audio et le minutage des sous-titres exportés. Gardez 1× pour conserver le minutage d’origine. La hauteur rend la voix plus aiguë ou plus grave par demi-tons sans modifier le minutage.|गति बदलने से ऑडियो की अवधि और निर्यात किए गए उपशीर्षकों का समय बदलता है। मूल समय बनाए रखने के लिए गति 1× रखें। समय बदले बिना सुर को सेमीटोन में ऊपर या नीचे करें।|يؤدي تغيير السرعة إلى تعديل مدة الصوت وتوقيت الترجمة المُصدّرة. أبقِ السرعة عند ‎1×‎ للحفاظ على التوقيت الأصلي. يمكنك رفع طبقة الصوت أو خفضها بأنصاف النغمات دون تغيير التوقيت.|调整语速会改变音频时长和导出字幕的时间。保持 1× 可保留原始时间。按半音升高或降低音高不会改变时间。|গতি বদলালে অডিওর দৈর্ঘ্য ও রপ্তানি করা সাবটাইটেলের সময় বদলে যায়। মূল সময় বজায় রাখতে গতি 1× রাখুন। সময় না বদলে সেমিটোনে স্বর উঁচু বা নিচু করতে পারেন।|Скорость меняет длительность аудио и время показа экспортированных субтитров. Для сохранения исходного времени оставьте 1×. Тон позволяет повысить или понизить голос на несколько полутонов без изменения времени.|Kecepatan mengubah durasi audio dan waktu tampil takarir yang diekspor. Pertahankan 1× agar waktunya tetap seperti semula. Naikkan atau turunkan nada suara dalam satuan semiton tanpa mengubah waktunya.
fidelity|High fidelity|Alta fidelidade|Alta fidelidad|Haute fidélité|उच्च गुणवत्ता|دقة عالية|高保真|উচ্চ মান|Высокая точность|Fidelitas tinggi
processor_auto|Auto (recommended)|Automático (recomendado)|Auto (recomendado)|Auto (recommandé)|स्वचालित (अनुशंसित)|تلقائي (موصى به)|自动（推荐）|স্বয়ংক্রিয় (প্রস্তাবিত)|Авто (рекомендуется)|Otomatis (disarankan)
processor_cpu|CPU · Processor|CPU · Processador|CPU · Procesador|CPU · Processeur|CPU · प्रोसेसर|CPU · المعالج|CPU · 处理器|CPU · প্রসেসর|CPU · Процессор|CPU · Prosesor
processor_gpu|GPU · Graphics card|GPU · Placa gráfica|GPU · Tarjeta gráfica|GPU · Carte graphique|GPU · ग्राफ़िक्स कार्ड|GPU · بطاقة الرسومات|GPU · 显卡|GPU · গ্রাফিক্স কার্ড|GPU · Видеокарта|GPU · Kartu grafis
processor_hint|Choose the device for high-fidelity speech decoding. Fast mode uses the CPU.|Escolhe o dispositivo para descodificar voz em alta fidelidade. O modo rápido usa o CPU.|Elige el dispositivo para decodificar voz en alta fidelidad. El modo rápido usa la CPU.|Choisissez le périphérique de décodage haute fidélité. Le mode rapide utilise le CPU.|उच्च गुणवत्ता में आवाज़ डिकोड करने के लिए डिवाइस चुनें। तेज़ मोड में CPU का उपयोग होता है।|اختر جهاز فك ترميز الصوت عالي الدقة. يستخدم الوضع السريع المعالج.|选择高保真语音解码设备。快速模式使用 CPU。|উচ্চ মানের কণ্ঠ ডিকোড করার ডিভাইস বাছুন। দ্রুত মোডে CPU ব্যবহার হয়।|Устройство декодирования в режиме высокой точности. Быстрый режим использует CPU.|Pilih perangkat untuk dekode suara fidelitas tinggi. Mode cepat memakai CPU.
processor_save_error|Could not save your device selection.|Não foi possível guardar a escolha do dispositivo.|No se pudo guardar la selección del dispositivo.|Impossible d’enregistrer le choix du périphérique.|डिवाइस का चयन सहेजा नहीं जा सका।|تعذر حفظ اختيار الجهاز.|无法保存设备选择。|ডিভাইসের পছন্দ সংরক্ষণ করা যায়নি।|Не удалось сохранить выбор устройства.|Pilihan perangkat tidak dapat disimpan.
gpu_unavailable|GPU unavailable|GPU indisponível|GPU no disponible|GPU indisponible|GPU उपलब्ध नहीं है|بطاقة الرسومات غير متاحة|GPU 不可用|GPU উপলব্ধ নেই|GPU недоступен|GPU tidak tersedia
gpu_fallback|The GPU could not process this audio. Voiceland switched to CPU and kept the same quality setting. Run the test to retry GPU acceleration.|A GPU não conseguiu processar este áudio. A Voiceland passou para o CPU e manteve a qualidade escolhida. Clica em Testar para voltar a tentar usar a GPU.|La GPU no pudo procesar el audio. Voiceland cambió a la CPU y mantuvo la calidad elegida. Pulsa Probar para volver a intentar usar la GPU.|Le GPU n’a pas pu traiter cet audio. Voiceland utilise le CPU avec la même qualité. Cliquez sur Tester pour réessayer le GPU.|GPU इस ऑडियो को प्रोसेस नहीं कर सका। Voiceland ने वही गुणवत्ता रखते हुए CPU पर काम जारी रखा। GPU फिर से आज़माने के लिए जाँचें चुनें।|تعذرت معالجة الصوت ببطاقة الرسومات. تحوّل Voiceland إلى المعالج مع الاحتفاظ بالجودة المختارة. اضغط على اختبار لإعادة المحاولة.|GPU 无法处理此音频。Voiceland 已切换到 CPU，保留原有音质设置。点击测试可重试 GPU 加速。|GPU অডিওটি প্রক্রিয়া করতে পারেনি। একই মান রেখে Voiceland CPU ব্যবহার করছে। GPU আবার চেষ্টা করতে পরীক্ষা চাপুন।|GPU не смог обработать звук. Voiceland перешёл на CPU с теми же настройками качества. Нажмите «Проверить», чтобы снова использовать GPU.|GPU gagal memproses audio. Voiceland beralih ke CPU tanpa mengubah pengaturan kualitas. Tekan Uji untuk mencoba GPU lagi.
gpu_compare|Test performance|Testar desempenho|Probar rendimiento|Tester les performances|प्रदर्शन जाँचें|اختبار الأداء|测试性能|কর্মক্ষমতা পরীক্ষা করুন|Проверить скорость|Uji performa
gpu_speed|Speed depends on your graphics card, processor and selected quality.|A velocidade depende da placa gráfica, do processador e da qualidade escolhida.|La velocidad depende de la tarjeta gráfica, el procesador y la calidad elegida.|La vitesse dépend de la carte graphique, du processeur et de la qualité choisie.|गति आपके ग्राफ़िक्स कार्ड, प्रोसेसर और चुनी गई गुणवत्ता पर निर्भर करती है।|تعتمد السرعة على بطاقة الرسوميات والمعالج والجودة المختارة.|生成速度取决于显卡、处理器和所选的音质。|গতি আপনার গ্রাফিক্স কার্ড, প্রসেসর ও নির্বাচিত মানের ওপর নির্ভর করে।|Скорость зависит от видеокарты, процессора и выбранного качества.|Kecepatan bergantung pada kartu grafis, prosesor, dan kualitas yang dipilih.
gpu_cpu|CPU|CPU|CPU|CPU|CPU|CPU|CPU|CPU|CPU|CPU
gpu_active|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}|GPU · {device}
gpu_faster|CPU · No GPU gain|CPU · Sem ganho|CPU · Sin mejora|CPU · Sans gain|CPU · कोई लाभ नहीं|CPU · لا تسريع|CPU · 无提速|CPU · গতি বাড়েনি|CPU · Без прироста|CPU · Tidak lebih cepat
gpu_pending|GPU test pending|GPU por testar|GPU sin probar|GPU à tester|GPU जाँच बाकी|GPU بانتظار الاختبار|GPU 待测试|GPU পরীক্ষা বাকি|GPU не проверен|GPU belum diuji
gpu_missing|GPU software missing|Falta software da GPU|Falta software de GPU|Logiciel GPU absent|GPU सॉफ़्टवेयर चाहिए|يلزم برنامج GPU|缺少 GPU 组件|GPU সফটওয়্যার নেই|Нужен модуль GPU|Perlu modul GPU
gpu_failed|CPU · GPU error|CPU · Erro na GPU|CPU · Error de GPU|CPU · Erreur GPU|CPU · GPU त्रुटि|CPU · خطأ في GPU|CPU · GPU 出错|CPU · GPU ত্রুটি|CPU · Ошибка GPU|CPU · GPU gagal
gpu_check|Test|Testar|Probar|Tester|जाँचें|اختبار|测试|পরীক্ষা|Проверить|Uji
gpu_install|Install|Instalar|Instalar|Installer|इंस्टॉल करें|تثبيت|安装|ইনস্টল|Установить|Pasang
gpu_confirm|Install the optional GPU software and test acceleration? The download may be several GB on NVIDIA cards.|Queres instalar o software opcional da placa gráfica e testar a aceleração? Em placas NVIDIA, a transferência pode ocupar vários GB.|¿Quieres instalar el software opcional de la GPU y probar la aceleración? En tarjetas NVIDIA, la descarga puede ocupar varios GB.|Installer le logiciel GPU facultatif et tester l’accélération ? Avec une carte NVIDIA, le téléchargement peut atteindre plusieurs Go.|वैकल्पिक GPU सॉफ़्टवेयर इंस्टॉल करके गति की जाँच करें? NVIDIA कार्ड के लिए कई GB डाउनलोड करने पड़ सकते हैं।|هل تريد تثبيت برنامج بطاقة الرسوميات الاختياري واختبار التسريع؟ قد يصل حجم التنزيل لبطاقات NVIDIA إلى عدة غيغابايت.|要安装可选的 GPU 软件并测试加速效果吗？使用 NVIDIA 显卡时，可能需要下载数 GB 的文件。|ঐচ্ছিক GPU সফটওয়্যার ইনস্টল করে গতি পরীক্ষা করবেন? NVIDIA কার্ডের জন্য কয়েক GB ডাউনলোড করতে হতে পারে।|Установить дополнительный модуль GPU и проверить ускорение? Для видеокарт NVIDIA может потребоваться загрузка нескольких ГБ.|Pasang perangkat lunak GPU opsional dan uji akselerasi? Untuk kartu NVIDIA, ukuran unduhan bisa mencapai beberapa GB.
gpu_test|Testing GPU acceleration|A testar a aceleração da GPU|Probando la aceleración de GPU|Test de l’accélération GPU|GPU की गति जाँची जा रही है|جارٍ اختبار تسريع GPU|正在测试 GPU 加速|GPU ত্বরণ পরীক্ষা চলছে|Проверка ускорения GPU|Menguji akselerasi GPU
fidelity_hint|Closer to the reference voice. Takes longer.|Mais próxima da voz original. Demora mais tempo.|Más cercana a la voz original. Tarda más.|Plus proche de la voix source. Plus lent.|मूल आवाज़ के करीब। अधिक समय लगेगा।|أقرب للصوت الأصلي. يستغرق وقتًا أطول.|更贴近原声，耗时更长。|মূল কণ্ঠের কাছাকাছি। বেশি সময় লাগে।|Ближе к оригиналу. Занимает больше времени.|Lebih mirip suara asli. Proses lebih lama.
codec_hint|Local pronunciation with Chatterbox voice conversion.|Pronúncia local com conversão de voz pelo Chatterbox.|Pronunciación local con conversión de voz de Chatterbox.|Prononciation locale avec conversion vocale Chatterbox.|स्थानीय उच्चारण और Chatterbox से आवाज़ का रूपांतरण।|نطق محلي مع تحويل الصوت باستخدام Chatterbox.|本地发音，使用 Chatterbox 转换声音。|স্থানীয় উচ্চারণ ও Chatterbox দিয়ে কণ্ঠ রূপান্তর।|Местное произношение и преобразование голоса в Chatterbox.|Pelafalan lokal dengan konversi suara Chatterbox.
importing|Opening file|A abrir o ficheiro|Abriendo archivo|Ouverture du fichier|फ़ाइल खुल रही है|جارٍ فتح الملف|正在打开文件|ফাইল খোলা হচ্ছে|Открытие файла|Membuka file
copying|Copying file|A copiar o ficheiro|Copiando archivo|Copie du fichier|फ़ाइल कॉपी हो रही है|جارٍ نسخ الملف|正在复制文件|ফাইল কপি হচ্ছে|Копирование файла|Menyalin file
detect_speakers|Detecting speakers|A detetar intervenientes|Detectando hablantes|Détection des locuteurs|वक्ताओं की पहचान हो रही है|جارٍ تمييز المتحدثين|正在识别说话人|বক্তাদের শনাক্ত করা হচ্ছে|Определение говорящих|Mendeteksi pembicara
transcribing_seconds|Transcribing · seconds|A transcrever · segundos|Transcribiendo · segundos|Transcription · secondes|लिप्यंतरण · सेकंड|جارٍ التفريغ · ثوانٍ|正在转录 · 秒|প্রতিলিপি তৈরি হচ্ছে · সেকেন্ড|Распознавание речи · секунды|Mentranskripsikan · detik
translating|Translating|A traduzir|Traduciendo|Traduction|अनुवाद हो रहा है|جارٍ الترجمة|正在翻译|অনুবাদ করা হচ্ছে|Перевод|Menerjemahkan
matching|Matching voices|A associar vozes|Asignando voces|Attribution des voix|आवाज़ें मिलाई जा रही हैं|جارٍ مطابقة الأصوات|正在匹配声音|কণ্ঠ মেলানো হচ্ছে|Подбор голосов|Mencocokkan suara
dubbing|Generating speech · lines|A gerar áudio · falas|Generando audio · frases|Création audio · répliques|ऑडियो बन रहा है · पंक्तियाँ|جارٍ توليد الصوت · الجمل|正在合成语音 · 句数|অডিও তৈরি হচ্ছে · সংলাপ|Озвучивание · реплики|Membuat audio · dialog
mixing|Mixing audio|A misturar o áudio|Mezclando audio|Mixage audio|ऑडियो मिश्रण|جارٍ مزج الصوت|正在混音|অডিও মেশানো হচ্ছে|Сведение звука|Mencampur audio
saving|Saving file|A guardar o ficheiro|Guardando archivo|Enregistrement du fichier|फ़ाइल सहेजी जा रही है|جارٍ حفظ الملف|正在保存文件|ফাইল সংরক্ষণ করা হচ্ছে|Сохранение файла|Menyimpan file
result_title|Translation ready|Tradução pronta|Traducción lista|Traduction prête|अनुवाद तैयार है|الترجمة جاهزة|翻译完成|অনুবাদ প্রস্তুত|Перевод готов|Terjemahan siap
result_audio|Audio ready|Áudio pronto|Audio listo|Audio prêt|ऑडियो तैयार है|الصوت جاهز|音频已就绪|অডিও প্রস্তুত|Аудио готово|Audio siap
result_next|What would you like to do next?|O que queres fazer a seguir?|¿Qué quieres hacer ahora?|Que souhaitez-vous faire ensuite ?|अब आप क्या करना चाहेंगे?|ماذا تريد أن تفعل الآن؟|接下来想做什么？|এবার কী করতে চান?|Что хотите сделать дальше?|Apa yang ingin kamu lakukan selanjutnya?
result_listen|Listen to translation|Ouvir tradução|Escuchar traducción|Écouter la traduction|अनुवाद सुनें|الاستماع إلى الترجمة|播放译文|অনুবাদ শুনুন|Слушать перевод|Dengarkan terjemahan
result_save|Save audio|Guardar áudio|Guardar audio|Enregistrer l’audio|ऑडियो सहेजें|حفظ الصوت|保存音频|অডিও সংরক্ষণ করুন|Сохранить аудио|Simpan audio
result_text|View plain text|Ver texto sem tempos|Ver texto sin tiempos|Voir le texte sans minutage|बिना समय का टेक्स्ट देखें|عرض النص دون توقيت|查看纯文本|সময় ছাড়া লেখা দেখুন|Текст без таймкодов|Lihat teks tanpa waktu
result_srt|View timed SRT|Ver SRT com tempos|Ver SRT con tiempos|Voir le SRT avec minutage|समय सहित SRT देखें|عرض SRT مع التوقيت|查看带时间码的 SRT|সময়সহ SRT দেখুন|SRT с таймкодами|Lihat SRT dengan waktu
result_edit|Edit voices and timing|Editar vozes e tempos|Editar voces y tiempos|Modifier les voix et le minutage|आवाज़ें और समय बदलें|تعديل الأصوات والتوقيت|编辑声音和时间|কণ্ঠ ও সময় বদলান|Изменить голоса и время|Edit suara dan waktu
result_export|Export text|Exportar texto|Exportar texto|Exporter le texte|टेक्स्ट निर्यात करें|تصدير النص|导出文本|লেখা রপ্তানি করুন|Экспорт текста|Ekspor teks
result_options|Options|Opções|Opciones|Options|विकल्प|خيارات|选项|বিকল্প|Параметры|Opsi
result_generate|Audio is generated the first time you listen or save it.|O áudio é gerado na primeira vez que o ouves ou guardas.|El audio se genera la primera vez que lo escuchas o lo guardas.|L’audio est généré à la première écoute ou sauvegarde.|पहली बार सुनने या सहेजने पर ऑडियो बनता है।|يُنشأ الصوت عند الاستماع إليه أو حفظه لأول مرة.|首次播放或保存时会生成音频。|প্রথমবার শুনলে বা সংরক্ষণ করলে অডিও তৈরি হয়।|Аудио создаётся при первом прослушивании или сохранении.|Audio dibuat saat pertama kali kamu mendengarkan atau menyimpannya.
result_speech|Generate and listen|Gerar e ouvir|Generar y escuchar|Générer et écouter|बनाएँ और सुनें|إنشاء الصوت والاستماع إليه|生成并播放|তৈরি করে শুনুন|Создать и прослушать|Buat dan dengarkan
fast_hint|Fast mode|Modo rápido|Modo rápido|Mode rapide|तेज़ मोड|الوضع السريع|快速模式|দ্রুত মোড|Быстрый режим|Mode cepat
auto_cast|Match voices by timbre in conversations|Associar vozes por timbre nas conversas|Asignar voces por timbre en las conversaciones|Associer les voix par timbre dans les conversations|बातचीत में आवाज़ के स्वर के अनुसार मिलान करें|مطابقة الأصوات حسب نبرتها في المحادثات|按音色为对话匹配声音|কথোপকথনে কণ্ঠস্বর মিলিয়ে দিন|Подбирать голоса по тембру в диалогах|Cocokkan warna suara dalam percakapan
child_hint|These are voice styles. Matching by sound cannot confirm age.|A sugestão baseia-se no timbre. Não é possível confirmar a idade pela voz.|La sugerencia se basa en el timbre. La voz no confirma la edad.|La suggestion repose sur le timbre. La voix ne confirme pas l’âge.|सुझाव आवाज़ की ध्वनि पर आधारित है। इससे उम्र की पुष्टि नहीं होती।|يعتمد الاقتراح على نبرة الصوت ولا يحدد العمر.|根据音色推荐，无法凭声音确认年龄。|কণ্ঠস্বরের ভিত্তিতে পরামর্শ দেওয়া হয়। বয়স নিশ্চিত করা যায় না।|Подбор по тембру не позволяет подтвердить возраст.|Saran berdasarkan warna suara. Usia tidak dapat dipastikan dari suara.
choose_unmatched|Choose a voice for this speaker. There was no clear match for reusing a voice.|Escolhe uma voz para esta pessoa. Não houve uma correspondência clara para reutilizar uma voz.|Elige una voz para esta persona. No hubo una coincidencia clara para reutilizar una voz.|Choisissez une voix pour cette personne. Aucune correspondance claire ne permet de réutiliser une voix.|इस वक्ता के लिए आवाज़ चुनें। किसी आवाज़ को दोबारा इस्तेमाल करने के लिए स्पष्ट मिलान नहीं मिला।|اختر صوتًا لهذا المتحدث. لم نجد تطابقًا واضحًا لإعادة استخدام صوت.|请为此人选择声音。未找到可重复使用的明确匹配项。|এই বক্তার জন্য একটি কণ্ঠ বেছে নিন। পুনরায় ব্যবহারের জন্য স্পষ্ট মিল পাওয়া যায়নি।|Выберите голос для этого участника. Не удалось определить, какой голос использовать повторно.|Pilih suara untuk pembicara ini. Tidak ada kecocokan yang jelas untuk menggunakan kembali suara.
auto_cast_tip|A manually selected voice goes to the first speaker. Review the other choices before generating audio.|Se escolheres uma voz, fica atribuída à primeira pessoa. Revê as restantes antes de gerar o áudio.|La voz elegida manualmente corresponde a la primera persona. Revisa las demás antes de generar el audio.|La voix choisie manuellement est attribuée à la première personne. Vérifiez les autres avant de générer le son.|चुनी गई आवाज़ पहले वक्ता को दी जाती है। ऑडियो बनाने से पहले बाकी आवाज़ें जाँचें।|يُسند الصوت المختار يدويًا إلى المتحدث الأول. راجع بقية الأصوات قبل إنشاء الصوت.|手动选择的声音将分配给第一位说话者。生成音频前请检查其余分配。|প্রথম বক্তা আপনার বেছে নেওয়া কণ্ঠ পাবেন। অডিও তৈরির আগে বাকিগুলি যাচাই করুন।|Выбранный вручную голос назначается первому собеседнику. Проверьте остальные голоса перед синтезом.|Suara pilihan Anda digunakan untuk pembicara pertama. Periksa yang lain sebelum membuat audio.
no_prompt|This profile has no saved audio and uses fast mode.|Este perfil não tem áudio guardado e usa o modo rápido.|Este perfil no tiene audio guardado y usa el modo rápido.|Ce profil sans audio enregistré utilise le mode rapide.|इस प्रोफ़ाइल में ऑडियो सहेजा नहीं गया है। तेज़ मोड सक्रिय है।|لا يحتوي هذا الملف على صوت محفوظ ويستخدم الوضع السريع.|此配置没有保存音频，使用快速模式。|এই প্রোফাইলে অডিও সংরক্ষিত নেই। দ্রুত মোড চালু আছে।|В этом профиле нет сохранённого аудио. Используется быстрый режим.|Profil ini tidak menyimpan audio dan menggunakan mode cepat.
model_hint|Run Update to install Chatterbox|Executa a atualização para instalar o Chatterbox|Actualiza para instalar Chatterbox|Lancez la mise à jour pour installer Chatterbox|Chatterbox इंस्टॉल करने के लिए अपडेट करें|شغّل التحديث لتثبيت Chatterbox|运行更新以安装 Chatterbox|Chatterbox ইনস্টল করতে আপডেট করুন|Запустите обновление для установки Chatterbox|Perbarui untuk memasang Chatterbox
retain_voice|Keep up to 10 seconds of audio in this local profile for high fidelity|Guardar até 10 segundos de áudio neste perfil local para alta fidelidade|Guardar hasta 10 segundos de audio en este perfil local para alta fidelidad|Conserver jusqu’à 10 s de son dans ce profil local pour la haute fidélité|उच्च गुणवत्ता के लिए इस स्थानीय प्रोफ़ाइल में 10 सेकंड तक का ऑडियो रखें|حفظ حتى 10 ثوانٍ من الصوت في الملف المحلي لدقة عالية|在此本地配置中保留最长 10 秒音频以提高保真度|উচ্চ মানের জন্য এই প্রোফাইলে ১০ সেকেন্ড পর্যন্ত অডিও রাখুন|Сохранить до 10 секунд аудио в локальном профиле для высокой точности|Simpan hingga 10 detik audio di profil lokal ini untuk fidelitas tinggi"""
for line in SYNTHESIS_TEXT.splitlines():
    key,*values=line.split('|')
    for lang,value in zip(LANGUAGES,values,strict=True):
        MESSAGES[lang][key]=value
