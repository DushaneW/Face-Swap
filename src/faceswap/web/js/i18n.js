import { storage } from "./dom.js";

const S = {
  // header
  "mode.photo": ["Zdjęcie", "Photo"],
  "mode.video": ["Wideo", "Video"],
  "mode.live": ["Na żywo", "Live"],
  "engine.ready": ["Gotowy", "Ready"],
  "engine.busy": ["Przetwarzanie", "Processing"],
  "engine.offline": ["Brak połączenia", "Disconnected"],
  "engine.tip": ["Silnik ONNX Runtime. Kliknij, aby zmienić urządzenie.", "ONNX Runtime engine. Click to change device."],
  "local": ["Lokalnie", "Local"],
  "local.tip": ["Zdjęcia i wideo są przetwarzane na tym komputerze. Nic nie jest wysyłane do internetu.", "Photos and videos are processed on this computer. Nothing is uploaded to the internet."],
  "prefs": ["Ustawienia", "Preferences"],
  "inspector.toggle": ["Parametry", "Parameters"],

  // source
  "source.title": ["Twarz źródłowa", "Source face"],
  "source.add": ["Dodaj zdjęcia twarzy", "Add face photos"],
  "source.addHint": ["1–5 zdjęć tej samej osoby · upuść lub wybierz", "1–5 photos of one person · drop or browse"],
  "source.addMore": ["Dodaj zdjęcia", "Add photos"],
  "source.clear": ["Wyczyść", "Clear"],
  "source.count": ["{n} z twarzą", "{n} with a face"],
  "source.identity": ["Tożsamość uśredniona z {n} zdjęć", "Identity averaged from {n} photos"],
  "source.identity1": ["Tożsamość z 1 zdjęcia · dodaj kolejne dla większego podobieństwa", "Identity from 1 photo · add more for a closer likeness"],
  "file.ok": ["Twarz wykryta", "Face detected"],
  "file.no_face": ["Nie wykryto twarzy", "No face detected"],
  "file.unreadable": ["Nieobsługiwany plik", "Unsupported file"],
  "file.too_large": ["Obraz jest za duży (ponad 100 MP)", "Image is too large (over 100 MP)"],
  "file.blocked": ["Zablokowane przez filtr treści", "Blocked by content filter"],
  "file.models_missing": ["Pobierz modele, aby analizować", "Download models to analyse"],
  "file.uploading": ["Wysyłanie…", "Uploading…"],
  "file.remove": ["Usuń", "Remove"],
  "file.replace": ["Zamień plik", "Replace file"],

  // target photo
  "target.title": ["Materiał docelowy", "Target"],
  "photo.add": ["Dodaj zdjęcie docelowe", "Add target photo"],
  "photo.addHint": ["JPG, PNG, WebP · upuść lub wybierz", "JPG, PNG, WebP · drop or browse"],
  "faces.title": ["Twarze do zamiany", "Faces to replace"],
  "faces.count": ["{sel} z {n}", "{sel} of {n}"],
  "faces.all": ["Wszystkie", "All"],
  "faces.none": ["Żadna", "None"],
  "faces.empty": ["Nie wykryto twarzy. Obniż próg w sekcji Detekcja.", "No faces detected. Lower the threshold under Detection."],
  "faces.hint": ["Kliknij twarz na podglądzie lub poniżej, aby ją zaznaczyć.", "Click a face in the viewer or below to toggle it."],

  // target video
  "video.add": ["Dodaj wideo docelowe", "Add target video"],
  "video.addHint": ["MP4, MOV, MKV, WebM · upuść lub wybierz", "MP4, MOV, MKV, WebM · drop or browse"],
  "video.who": ["Kogo zamienić", "Who to replace"],
  "video.mode.all": ["Wszystkich", "Everyone"],
  "video.mode.largest": ["Największą", "Largest"],
  "video.mode.reference": ["Jedną osobę", "One person"],
  "video.pick": ["Wskaż osobę", "Pick person"],
  "video.pickAgain": ["Zmień osobę", "Change person"],
  "video.pickHint": ["Przewiń do kadru z tą osobą i kliknij jej twarz.", "Scrub to a frame showing the person and click their face."],
  "video.refSet": ["Wzór z {t}", "Reference from {t}"],
  "video.refNone": ["Nie wskazano osoby", "No person picked"],
  "video.range": ["Zakres", "Range"],
  "video.start": ["Początek", "Start"],
  "video.length": ["Długość", "Length"],
  "video.toEnd": ["Do końca", "To the end"],
  "video.fps": ["{n} kl/s", "{n} fps"],

  // live
  "live.camera": ["Kamera", "Camera"],
  "live.cameraDefault": ["Domyślna kamera", "Default camera"],
  "live.mirror": ["Lustrzane odbicie", "Mirror"],
  "live.pip": ["Podgląd oryginału", "Show original"],
  "live.start": ["Włącz kamerę", "Start camera"],
  "live.stop": ["Zatrzymaj", "Stop"],
  "live.denied": ["Brak dostępu do kamery", "Camera access denied"],
  "live.deniedBody": ["Zezwól przeglądarce na użycie kamery i spróbuj ponownie.", "Allow camera access in your browser and try again."],
  "live.idle": ["Kamera wyłączona", "Camera off"],
  "live.running": ["Na żywo", "Live"],
  "live.snapshot": ["Zrzut klatki", "Snapshot"],
  "live.record": ["Nagrywaj", "Record"],
  "live.recordStop": ["Zakończ nagrywanie", "Stop recording"],
  "live.recordFailed": ["Ta przeglądarka nie nagrywa wideo z płótna", "This browser cannot record the canvas"],
  "live.recordHint": ["Nagranie zapisze się w pobranych plikach po zatrzymaniu.", "The recording is saved to your downloads when you stop."],
  "stat.rec": ["nagr.", "rec"],
  "live.note": ["Na żywo wyostrzanie jest wyłączone, żeby utrzymać niskie opóźnienie. Wymaga GPU.", "Enhancement is off in live mode to keep latency low. Needs a GPU."],
  "insp.liveQuality": ["Na żywo: 128 px jest najpłynniejsze, 256 px ostrzejsze, ale wolniejsze.", "Live: 128 px is the smoothest, 256 px is sharper but slower."],

  // viewer
  "view.original": ["Oryginał", "Original"],
  "view.compare": ["Porównanie", "Compare"],
  "view.result": ["Wynik", "Result"],
  "view.download": ["Pobierz", "Download"],
  "guide.photo.title": ["Zamiana twarzy na zdjęciu", "Swap a face in a photo"],
  "guide.video.title": ["Zamiana twarzy w wideo", "Swap a face in a video"],
  "guide.live.title": ["Zamiana twarzy na żywo", "Live face swap"],
  "guide.lead": ["Pliki możesz upuścić tutaj albo wkleić ze schowka (Ctrl+V).", "Drop files here or paste them from the clipboard (Ctrl+V)."],
  "guide.step.source": ["Dodaj zdjęcia swojej twarzy", "Add photos of your face"],
  "guide.step.photo": ["Dodaj zdjęcie docelowe", "Add a target photo"],
  "guide.step.video": ["Dodaj wideo docelowe", "Add a target video"],
  "guide.step.camera": ["Włącz kamerę", "Start the camera"],
  "guide.step.swap": ["Zamień twarz", "Swap the face"],
  "guide.step.render": ["Renderuj wideo", "Render the video"],
  "guide.browse": ["Wybierz plik", "Browse"],

  // status
  "status.ready": ["Gotowe", "Ready"],
  "status.uploading": ["Wysyłanie pliku…", "Uploading file…"],
  "status.detecting": ["Wykrywanie twarzy…", "Detecting faces…"],
  "status.models": ["Pobieranie modelu {name}", "Downloading model {name}"],
  "status.processing": ["Zamiana twarzy…", "Swapping faces…"],
  "status.rendering": ["Renderowanie klatek", "Rendering frames"],
  "status.encoding": ["Kodowanie wideo…", "Encoding video…"],
  "status.donePhoto": ["Zamieniono {n} · {ms} ms", "Swapped {n} · {ms} ms"],
  "status.doneVideo": ["Wyrenderowano {frames} klatek w {s}", "Rendered {frames} frames in {s}"],
  "status.cancelled": ["Przerwano", "Stopped"],
  "status.failed": ["Nie udało się", "Failed"],
  "faces.n": ["{n} twarz", "{n} face"],
  "faces.nPlural": ["{n} twarze", "{n} faces"],
  "stat.speed": ["prędkość", "speed"],
  "stat.latency": ["opóźnienie", "latency"],
  "stat.faces": ["twarze", "faces"],
  "stat.encoder": ["enkoder", "encoder"],
  "stat.frames": ["klatki", "frames"],

  // inspector
  "insp.swap": ["Zamiana", "Swap"],
  "insp.preset": ["Preset", "Preset"],
  "insp.presetNote": ["Ustawia rozdzielczość, wyostrzanie i maski naraz.", "Sets resolution, enhancement and masks in one go."],
  "preset.fast": ["Szybki", "Fast"],
  "preset.balanced": ["Zbalansowany", "Balanced"],
  "preset.best": ["Najlepszy", "Best"],
  "insp.quality": ["Rozdzielczość zamiany", "Swap resolution"],
  "q.fast": ["Szybka", "Fast"],
  "q.balanced": ["Średnia", "Balanced"],
  "q.best": ["Najlepsza", "Best"],
  "insp.qualityNote": ["Wyższa rozdzielczość daje ostrzejsze detale kosztem czasu.", "Higher resolution gives sharper detail at the cost of time."],
  "insp.enhance": ["Wyostrzanie", "Enhancement"],
  "insp.enhancer": ["Model", "Model"],
  "enh.none": ["Wyłączone", "Off"],
  "insp.strength": ["Siła", "Strength"],
  "insp.fidelity": ["Wierność oryginałowi", "Fidelity to input"],
  "insp.mask": ["Maska", "Mask"],
  "insp.parser": ["Kształt twarzy", "Face shape"],
  "insp.parserNote": ["Włosy i tło pozostają nietknięte", "Keeps hair and background untouched"],
  "insp.occlusion": ["Przeszkody", "Occlusions"],
  "insp.occlusionNote": ["Dłonie, mikrofon, okulary przed twarzą", "Hands, mic or glasses in front of the face"],
  "insp.keepMouth": ["Zachowaj oryginalne usta", "Keep original mouth"],
  "insp.keepMouthNote": ["Lepsza synchronizacja ust z dźwiękiem w wideo", "Better lip sync in videos"],
  "insp.color": ["Dopasowanie koloru skóry", "Skin tone match"],
  "insp.blur": ["Miękkość krawędzi", "Edge softness"],
  "insp.detect": ["Detekcja", "Detection"],
  "insp.threshold": ["Próg pewności", "Confidence threshold"],
  "insp.thresholdNote": ["Niżej wykrywa więcej, także małe i odwrócone twarze.", "Lower finds more, including small and turned faces."],
  "insp.detSize": ["Rozdzielczość detektora", "Detector resolution"],
  "insp.detNormal": ["Zwykła", "Normal"],
  "insp.detLarge": ["Duża", "Large"],
  "insp.detMax": ["Maks.", "Max"],
  "insp.detSizeNote": ["Większa znajduje małe twarze na zdjęciach grupowych, ale działa wolniej.", "Larger finds small faces in group photos but is slower."],
  "insp.video": ["Wideo", "Video"],
  "insp.smoothing": ["Wygładzanie ruchu", "Motion smoothing"],
  "insp.refThreshold": ["Podobieństwo do wskazanej osoby", "Match to picked person"],
  "insp.output": ["Wyjście", "Output"],
  "insp.watermark": ["Znaczek „AI”", "“AI” badge"],
  "insp.watermarkNote": ["Oznacza wynik jako wygenerowany", "Marks the result as generated"],
  "insp.download": ["Pobierze się przy pierwszym użyciu · {mb} MB", "Downloads on first use · {mb} MB"],
  "insp.off": ["wył.", "off"],

  // actions
  "act.swap": ["Zamień twarz", "Swap face"],
  "act.swapN": ["Zamień {n} twarze", "Swap {n} faces"],
  "act.render": ["Renderuj wideo", "Render video"],
  "act.stop": ["Zatrzymaj", "Stop"],
  "act.needSource": ["Najpierw dodaj zdjęcie twarzy źródłowej", "Add a source face photo first"],
  "act.needPhoto": ["Dodaj zdjęcie docelowe", "Add a target photo"],
  "act.needVideo": ["Dodaj wideo docelowe", "Add a target video"],
  "act.needFaces": ["Zaznacz co najmniej jedną twarz", "Select at least one face"],
  "act.needRef": ["Wskaż osobę do zamiany", "Pick the person to replace"],
  "act.busy": ["Trwa inne zadanie", "Another task is running"],
  "act.models": ["Najpierw pobierz wymagane modele", "Download the required models first"],
  "act.shortcut": ["Ctrl + Enter", "Ctrl + Enter"],

  // models notice + prefs
  "models.missing": ["Wymagane modele nie są jeszcze pobrane ({mb} MB).", "Required models aren't downloaded yet ({mb} MB)."],
  "models.download": ["Pobierz", "Download"],
  "models.downloading": ["Pobieranie {name}", "Downloading {name}"],
  "prefs.general": ["Ogólne", "General"],
  "prefs.models": ["Modele", "Models"],
  "prefs.about": ["O projekcie", "About"],
  "prefs.language": ["Język", "Language"],
  "prefs.device": ["Urządzenie obliczeniowe", "Compute device"],
  "prefs.deviceNote": ["CUDA i TensorRT dla kart NVIDIA, DirectML dla AMD i Intel w Windows.", "CUDA and TensorRT for NVIDIA, DirectML for AMD and Intel on Windows."],
  "prefs.deviceBusy": ["Nie można zmienić urządzenia w trakcie przetwarzania.", "The device can't change while processing."],
  "prefs.consent": ["Zasady użycia", "Usage terms"],
  "prefs.consentAccepted": ["Zaakceptowane na tym urządzeniu", "Accepted on this device"],
  "prefs.consentView": ["Pokaż", "View"],
  "models.lead": ["Modele są przechowywane lokalnie w folderze models/. Opcjonalne pobierają się przy pierwszym użyciu.", "Models are stored locally in the models/ folder. Optional ones download on first use."],
  "models.col.file": ["Plik", "File"],
  "models.col.purpose": ["Zastosowanie", "Purpose"],
  "models.col.size": ["Rozmiar", "Size"],
  "models.col.state": ["Stan", "Status"],
  "models.ready": ["Pobrany", "Ready"],
  "models.notReady": ["Niepobrany", "Not downloaded"],
  "models.required": ["wymagany", "required"],
  "models.summary": ["Pobrano {a} z {b} · {mb} MB na dysku", "{a} of {b} downloaded · {mb} MB on disk"],
  "models.getRequired": ["Pobierz wymagane", "Download required"],
  "models.getAll": ["Pobierz wszystkie", "Download all"],
  "purpose.face detection": ["Detekcja twarzy", "Face detection"],
  "purpose.face identity": ["Tożsamość twarzy", "Face identity"],
  "purpose.face swap": ["Zamiana twarzy", "Face swap"],
  "purpose.face parsing mask": ["Maska kształtu twarzy", "Face shape mask"],
  "purpose.content safety filter": ["Filtr treści", "Content filter"],
  "purpose.occlusion mask (hands, hair)": ["Maska przeszkód", "Occlusion mask"],
  "purpose.face enhancer": ["Wyostrzanie twarzy", "Face enhancement"],

  // about
  "about.what": ["Face Swap zamienia twarze na zdjęciach, w wideo i na żywo. Działa w całości na Twoim komputerze przez ONNX Runtime.", "Face Swap swaps faces in photos, videos and live video. It runs entirely on your computer via ONNX Runtime."],
  "about.pipeline": ["Pipeline", "Pipeline"],
  "about.rules": ["Odpowiedzialne użycie", "Responsible use"],
  "about.r1": ["Używaj tylko twarzy osób, które wyraziły zgodę.", "Only use faces of people who have given consent."],
  "about.r2": ["Nie twórz treści intymnych, podszywania się, oszustw ani dezinformacji. W wielu krajach to przestępstwo.", "Don't create intimate content, impersonation, fraud or disinformation. In many countries it is a crime."],
  "about.r3": ["Materiały o charakterze intymnym są blokowane, a wyniki oznaczane jako wygenerowane przez AI.", "Explicit material is blocked and results are labelled as AI-generated."],
  "about.licenses": ["Licencje", "Licenses"],
  "about.l1": ["Kod Face Swap: MIT.", "Face Swap code: MIT."],
  "about.l2": ["Modele InsightFace (inswapper, ArcFace, SCRFD): tylko do użytku niekomercyjnego. GFPGAN, CodeFormer i GPEN mają własne licencje.", "InsightFace models (inswapper, ArcFace, SCRFD): non-commercial use only. GFPGAN, CodeFormer and GPEN have their own licenses."],
  "about.l3": ["Ikony: Lucide (ISC).", "Icons: Lucide (ISC)."],

  // consent
  "consent.title": ["Zanim zaczniesz", "Before you start"],
  "consent.lead": ["Face Swap jest narzędziem twórczym. Kontynuując, potwierdzasz, że:", "Face Swap is a creative tool. By continuing you confirm that:"],
  "consent.c1": ["masz zgodę osób, których twarze przetwarzasz,", "you have consent from the people whose faces you process,"],
  "consent.c2": ["nie użyjesz wyników do oszustw, nękania, podszywania się ani treści intymnych,", "you won't use results for fraud, harassment, impersonation or intimate content,"],
  "consent.c3": ["rozumiesz, że wyniki są oznaczane jako wygenerowane przez AI.", "you understand that results are labelled as AI-generated."],
  "consent.accept": ["Akceptuję", "I agree"],
  "consent.cancel": ["Anuluj", "Cancel"],
  "keys.title": ["Skróty klawiszowe", "Keyboard shortcuts"],
  "keys.run": ["Zamień twarz / renderuj wideo", "Swap face / render video"],
  "keys.paste": ["Wklej obraz ze schowka", "Paste an image"],
  "keys.help": ["Ta lista", "This list"],
  "close": ["Zamknij", "Close"],

  // errors
  "err.title": ["Nie udało się", "Couldn't complete"],
  "err.consent": ["Zaakceptuj zasady użycia, aby kontynuować.", "Accept the usage terms to continue."],
  "err.no_source": ["Dodaj zdjęcie z wyraźnie widoczną twarzą źródłową.", "Add a photo with a clearly visible source face."],
  "err.no_source_face": ["Na zdjęciu źródłowym nie wykryto twarzy.", "No face was detected in the source photo."],
  "err.no_target": ["Dodaj zdjęcie docelowe.", "Add a target photo."],
  "err.no_video": ["Dodaj wideo docelowe.", "Add a target video."],
  "err.no_selection": ["Zaznacz co najmniej jedną twarz do zamiany.", "Select at least one face to replace."],
  "err.no_target_face": ["Nie znaleziono zaznaczonych twarzy. Spróbuj obniżyć próg detekcji.", "The selected faces weren't found. Try lowering the detection threshold."],
  "err.no_reference": ["Wskaż osobę do zamiany na kadrze wideo.", "Pick the person to replace in a video frame."],
  "err.blocked": ["Wykryto treści o charakterze intymnym. Face Swap ich nie przetwarza.", "Explicit content detected. Face Swap doesn't process it."],
  "err.unreadable": ["Nie można odczytać tego pliku.", "This file can't be read."],
  "err.unsupported_video": ["Ten format wideo nie jest obsługiwany. Użyj MP4, MOV, MKV, AVI lub WebM.", "This video format isn't supported. Use MP4, MOV, MKV, AVI or WebM."],
  "err.busy": ["Poczekaj na zakończenie bieżącego zadania.", "Wait for the current task to finish."],
  "err.model_download": ["Nie udało się pobrać modelu. Sprawdź połączenie z internetem.", "A model failed to download. Check your internet connection."],
  "err.models_missing": ["Najpierw pobierz wymagane modele.", "Download the required models first."],
  "err.bad_settings": ["Nieprawidłowe ustawienia przetwarzania.", "Invalid processing settings."],
  "err.too_large": ["Plik jest za duży.", "The file is too large."],
  "err.unknown_model": ["Nieznany model.", "Unknown model."],
  "err.not_found": ["Zadanie już nie istnieje.", "This task no longer exists."],
  "err.bad_device":["To urządzenie nie jest dostępne.", "This device isn't available."],
  "err.network": ["Brak połączenia z silnikiem Face Swap. Sprawdź, czy aplikacja działa.", "Can't reach the Face Swap engine. Check that the app is running."],
  "err.internal": ["Wystąpił błąd przetwarzania.", "A processing error occurred."],
};

let lang = storage.get("lang", null);

export function setLang(l) {
  lang = l === "pl" ? "pl" : "en";
  storage.set("lang", lang);
  document.documentElement.lang = lang;
}

export function initLang(serverDefault) {
  if (!lang) lang = serverDefault === "pl" ? "pl" : "en";
  document.documentElement.lang = lang;
}

export const getLang = () => lang || "en";

export function t(key, vars) {
  const entry = S[key];
  let s = entry ? entry[getLang() === "en" ? 1 : 0] : key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, v);
  return s;
}

export const has = (key) => key in S;

export function facesLabel(n) {
  if (getLang() === "en") return t(n === 1 ? "faces.n" : "faces.nPlural", { n });
  // Polish: 1 twarz, 2–4 twarze, 5+ twarzy
  if (n === 1) return `${n} twarz`;
  const d = n % 10, dd = n % 100;
  return `${n} ${d >= 2 && d <= 4 && !(dd >= 12 && dd <= 14) ? "twarze" : "twarzy"}`;
}
