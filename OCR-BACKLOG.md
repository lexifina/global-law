# OCR backlog

Some official law is published only as scans, with no text layer. Global-law takes law text only from its official source and never guesses at it, so these documents wait in OCR queues until someone reads them. **This is a good place to contribute**: each queue is a public repository with the scans, a manifest of where each came from and which corpus it belongs to, and the steps for sending text back.

1,236 scanned documents in 10 queues:

| Queue | Jurisdiction | PDFs | Years | Belongs to |
|---|---|---:|---|---|
| [brazil-amapa-ocr-queue](https://github.com/lexifina/brazil-amapa-ocr-queue) | Brazil: Amapá | 24 | 2025–2026 | `brazil-santana-city-law` (not yet created: its law is all scans) |
| [brazil-amazonas-ocr-queue](https://github.com/lexifina/brazil-amazonas-ocr-queue) | Brazil: Amazonas | 4 | 2026–2026 | `brazil-manacapuru-city-law` (not yet created: its law is all scans) |
| [brazil-espirito-santo-ocr-queue](https://github.com/lexifina/brazil-espirito-santo-ocr-queue) | Brazil: Espírito Santo | 10 | 2012–2019 | [brazil-cachoeiro-de-itapemirim-city-law](https://github.com/lexifina/brazil-cachoeiro-de-itapemirim-city-law) |
| [brazil-mato-grosso-ocr-queue](https://github.com/lexifina/brazil-mato-grosso-ocr-queue) | Brazil: Mato Grosso | 97 | 2000–2026 | `brazil-barra-do-garcas-city-law` (not yet created: its law is all scans), [brazil-caceres-city-law](https://github.com/lexifina/brazil-caceres-city-law), `brazil-diamantino-city-law` (not yet created: its law is all scans), [brazil-tangara-da-serra-city-law](https://github.com/lexifina/brazil-tangara-da-serra-city-law) |
| [brazil-paraiba-ocr-queue](https://github.com/lexifina/brazil-paraiba-ocr-queue) | Brazil: Paraíba | 189 | 1985–2026 | `brazil-bayeux-city-law` (not yet created: its law is all scans), `brazil-campina-grande-city-law` (not yet created: its law is all scans) |
| [brazil-rio-grande-do-sul-ocr-queue](https://github.com/lexifina/brazil-rio-grande-do-sul-ocr-queue) | Brazil: Rio Grande do Sul | 399 | 2018–2025 | `brazil-erechim-city-law` (not yet created: its law is all scans), [brazil-uruguaiana-city-law](https://github.com/lexifina/brazil-uruguaiana-city-law) |
| [brazil-sergipe-ocr-queue](https://github.com/lexifina/brazil-sergipe-ocr-queue) | Brazil: Sergipe | 15 | 2022–2026 | `brazil-lagarto-city-law` (not yet created: its law is all scans) |
| [indonesia-central-java-ocr-queue](https://github.com/lexifina/indonesia-central-java-ocr-queue) | Indonesia: Central Java | 159 | 1976–2008 | [indonesia-central-java-law](https://github.com/lexifina/indonesia-central-java-law) `cities/salatiga`, [indonesia-semarang-regency-law](https://github.com/lexifina/indonesia-semarang-regency-law) |
| [indonesia-east-java-ocr-queue](https://github.com/lexifina/indonesia-east-java-ocr-queue) | Indonesia: East Java | 158 | 1968–2025 | [indonesia-bojonegoro-regency-law](https://github.com/lexifina/indonesia-bojonegoro-regency-law), [indonesia-lamongan-regency-law](https://github.com/lexifina/indonesia-lamongan-regency-law), [indonesia-tulungagung-regency-law](https://github.com/lexifina/indonesia-tulungagung-regency-law) |
| [indonesia-ocr-queue](https://github.com/lexifina/indonesia-ocr-queue) | Indonesia: other provinces, regencies and cities | 181 | 1967–2026 | [indonesia-banten-law](https://github.com/lexifina/indonesia-banten-law) `regencies/serang`, [indonesia-central-papua-law](https://github.com/lexifina/indonesia-central-papua-law) `regencies/intan-jaya`, [indonesia-east-kalimantan-law](https://github.com/lexifina/indonesia-east-kalimantan-law) `regencies/berau`, [indonesia-east-nusa-tenggara-law](https://github.com/lexifina/indonesia-east-nusa-tenggara-law) `regencies/lembata` … |

## How to contribute

1. Pick a queue and documents from its `manifest.jsonl`.
2. OCR the PDF in `files/<sha256>.pdf` and check the text against the scan: the wording must match the official document exactly.
3. Open a pull request on the queue adding `text/<sha256>.md`, saying which tool you used and how you checked it.

Lexifina then commits each checked text into the corpus it belongs to, dated by the act's own date and with the source URL from the manifest, and global-law takes it in as usual ([CONTRIBUTING.md](CONTRIBUTING.md)).

The scans are official acts, which neither country protects by copyright: Brazil, Lei nº 9.610/1998, art. 8º, IV; Indonesia, UU Nomor 28 Tahun 2014, Pasal 42. Each queue's LICENSE says so.
