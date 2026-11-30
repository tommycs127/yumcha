# 🍵 Yumcha

[![Status](<https://img.shields.io/badge/status-Alpha_(Feature--complete)-red>)](#)
[![Python](https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-3120/)
[![Documentation](https://img.shields.io/badge/docs-Sphinx-blue?logo=sphinx&logoColor=white)](https://tommycs127.github.io/yumcha/)
[![License](https://img.shields.io/badge/license-Apache_2.0-green?logo=apache&logoColor=white)](LICENSE)
[![Made in](https://img.shields.io/badge/made_in-Hong_Kong-CC3399)](#)

> [!CAUTION]
> This project is in its **early stages**, actively evolving through experimentation and discovery. The API and functionality are **highly unstable** and subject to breaking changes without notice. Outputs are **not guaranteed to be correct** and manual verification is strongly advised. **Use at your own risk.**

**Yumcha** is a declarative, phonology-oriented transliteration engine for Cantonese and other languages.

Rather than maintaining $O(n^2)$ conversion tables between every combination of transcription systems, Yumcha maps schemes to a shared intermediate phonological representation. This allows any supported scheme to be converted into any other with zero glue code.

![Introduction](/docs/media/readme/intro.svg)

Each scheme is defined independently against the language's phonological representation. Adding a new scheme therefore does not require implementing a separate conversion path for every existing scheme.

> "Yumcha" is a play on Cantonese words. While it traditionally means "drinking tea" (<ruby>飲<rt>jɐm˧˥</rt>茶<rt>t͡sʰaː˩</rt>), it also sounds like a "phonological lookup" (<ruby>音<rt>jɐm˥</rt>查<rt>t͡sʰaː˩</rt>).
>
> Just as tea brings people together, this engine aims to bridge different transcription and phonetic schemes!

## ✨ Features

- **Shared intermediate representation** — Convert between schemes without maintaining pairwise conversion tables.
- **Declarative scheme definitions** — Define phonologies and transcription schemes as data rather than implementing language-specific conversion logic.
- **Bidirectional conversion** — Convert between a scheme and its intermediate representation in either direction.
- **Scheme-to-scheme conversion** — Convert directly between different schemes within the same language.
- **Constraint-based matching** — Resolve ambiguous and context-dependent representations using indexed constraints.
- **Phonological validation** — Reject combinations that do not conform to the language's defined phonology.
- **Cross-rule negative inference** — Automatically derive forbidden context combinations from existing mapping rules to prevent ambiguous or invalid conversions.
- **Syllable table generation** — Enumerate the valid syllable space and inspect coverage across schemes.
- **Modular & extensible** — Add languages and schemes without modifying the conversion engine.
- **Command-line interface (CLI)** — Run conversions, parsing, and table exports directly from the terminal.
- **Zero runtime dependencies** — The core engine uses only the Python standard library.
- **Type-hinted** — Built with modern Python 3.12+ type hints for IDE support and readability.

## 🤔 Why Yumcha?

Transcription systems rarely differ only by symbol substitution. They may:

- Divide syllables into different components;
- Encode tone in different positions or forms;
- Distinguish phonological features that another scheme merges;
- Use different representations for the same sound;
- Impose scheme-specific restrictions on which combinations can be written.

As a result, maintaining pairwise conversion tables becomes increasingly difficult as the number of schemes grows.

For example, with 4 schemes, a pairwise approach requires 6 relationships, while Yumcha's hub-and-spoke approach gives each scheme a relationship with the language's intermediate representation:

![Comparison](/docs/media/readme/why-comparison.svg)

This allows the conversion engine to remain generic while the linguistic details live in the language and scheme definitions.

## 📋 Requirements

Python 3.12 or above.

## 📦 Installation

Yumcha is currently under active development and is not yet a stable release. Install the development version directly from GitHub:

```bash
pip install git+https://github.com/tommycs127/yumcha.git
```

## 🚀 Quick start

### Python API

Load a bundled language and convert a syllable between schemes:

```python
from yumcha.loaders.tsv import load_language

cantonese = load_language("cantonese")

converted = cantonese.convert_scheme_to_scheme(
    "seot1",
    from_scheme_id="jyutping",
    to_scheme_id="ile",
)

print(str(converted.representation))  # Output: 'soet7'
```

Under the hood, Yumcha routes the conversion through the Cantonese phonological representation:

![Conversion](/docs/media/readme/quickstart-conversion.svg)

You can also inspect the parsed component structure of the converted result:

```python
print(repr(converted.representation))
```

Output:

```python
Ile(
    initial='s',
    nucleus='oe',
    coda='t',
    tone='7'
)
```

### Command-Line Interface

Yumcha also provides a command-line interface for converting text directly from the terminal.

#### Convert between schemes

```bash
# Jyutping to ILE
yumcha --language cantonese convert --from jyutping --to ile "seot1"

# Jyutping to the intermediate representation
yumcha --language cantonese convert --from jyutping "seot1"

# Intermediate representation to Jyutping
yumcha --language cantonese convert --to jyutping "t͡sʰɵt̚˧"
```

By default, input and output tokens are separated by spaces. You can customize the delimiters with `--input-separator` and `--output-separator`.

#### Read input from standard input

Omit the positional text argument to read input from standard input:

```bash
echo "seot1" | yumcha --language cantonese convert --from jyutping --to ile
```

#### Explore available commands

```bash
yumcha --help
yumcha --language cantonese convert --help
```

Use `--dir` to load language data from a custom directory instead of the built-in data.

## 🔧 Loading languages

`load_language()` reads the language's phonology and scheme definitions from the supplied resource directory and compiles them into a `Language` instance:

```python
from yumcha.loaders.tsv import load_language

# Bundled in the package
cantonese = load_language("cantonese")

# From a custom language directory
colang = load_language(
    "colang",
    directory="/path/to/directory",
)
```

### Selective scheme loading

You can select which schemes to load by passing a string list to `schemes_to_load`:

```python
cantonese = load_language("cantonese", schemes_to_load=["ile", "jyutping"])
```

> [!NOTE]
> All strings in the list `schemes_to_load` must be valid scheme names defined in the directory.

### Adding custom schemes

A custom scheme can be loaded from a TSV file and added to an existing language:

```python
from yumcha.loaders.tsv import load_scheme_from_tsv

my_scheme = load_scheme_from_tsv("/path/to/my_scheme.tsv")
cantonese.add_scheme(my_scheme)
```

> [!NOTE]
> Custom schemes must conform to the language's underlying phonology. Otherwise, Yumcha will raise an exception when the scheme is added. Consult the `Language.phonology` property or the language's source files for the required phonemes and their underlying constraints. For bundled data, see the language's `phonology.tsv` in the [`/src/yumcha/data`](/src/yumcha/data) directory.
>
> See [Adding a language and custom schemes](/docs/custom-phonology-and-schemes.md) for the file format and a complete example.

## 📋 Getting available schemes

The schemes registered for a language are available through `Language.schemes`:

```python
print(list(cantonese.schemes))
```

Output:

```python
[
    'braille',
    'conway',
    'hangul',
    ...,
    'x',
    'yale',
    'yutyut'
]
```

> [!NOTE]
> `Language.schemes` returns a read-only `dict` view. Avoid printing it directly, as it contains verbose scheme objects.

## 📚 Working with Yumcha

### Tokenization

> [!NOTE]
> Tokenization splits a string into all matching component combinations without phonological validation. See the [Parsing](#parsing) section if you need validated, unambiguous results.

#### Tokenizing an Intermediate String

`tokenize_to_intermediate()` splits an intermediate string into matching component combinations:

```python
for representation in cantonese.tokenize_to_intermediate("t͡sʰaːk̚˧"):
    print(repr(representation))
```

Output:

```python
Cantonese(
    initial='t͡sʰ',
    nucleus='aː',
    coda='k̚',
    tone='˧'
)
```

For any `Representation` object, individual components can be accessed as attributes, and `str()` formats it back into a string:

```python
representation.initial  # 't͡sʰ'
representation.coda  # 'k̚'
str(representation)  # 't͡sʰaːk̚˧'
```

> [!NOTE]
> A properly defined intermediate scheme should always yield a single combination for a valid input string. If multiple combinations occur, it indicates ambiguity in the scheme definition itself.
>
> Because a valid intermediate scheme yields only one result, indexing is more direct:
>
> ```python
> representation = cantonese.tokenize_to_intermediate("t͡sʰaːk̚˧")[0]
> ```

#### Tokenizing a scheme string

`tokenize_to_scheme()` splits a scheme string into all possible component combinations:

```python
for representation in cantonese.tokenize_to_scheme("chēun", scheme_id="yale"):
    print(repr(representation))
```

Output:

```python
Yale(
    initial='ch',
    nucleus_before_tone_diacritic='e',
    tone_diacritic='̄',
    nucleus_after_tone_diacritic='u',
    coda_vowel='',
    tone_h='',
    coda_consonant='n'
)
Yale(
    initial='ch',
    nucleus_before_tone_diacritic='e',
    tone_diacritic='̄',
    nucleus_after_tone_diacritic='',
    coda_vowel='u',
    tone_h='',
    coda_consonant='n'
)
```

### Parsing

#### Parsing an intermediate string

`parse_to_intermediate()` parses an intermediate string into a validated, structured representation:

```python
parsed = cantonese.parse_to_intermediate("kɪŋ˧˥")
print(repr(parsed))
```

Output:

```python
Cantonese(
    initial='k',
    nucleus='ɪ',
    coda='ŋ',
    tone='˧˥'
)
```

You can also pass a `scheme_id` to validate the string against a specific scheme's constraints:

```python
parsed = cantonese.parse_to_intermediate("tiːu̯˧", scheme_id="slwong_roman")
# Cantonese(...)

parsed = cantonese.parse_to_intermediate("tɛːu̯˧", scheme_id="slwong_roman")
# Raises NoMatchError (scheme "slwong_roman" does not support "ɛːu̯")
```

#### Parsing a scheme string

`parse_to_scheme()` parses a scheme string into a validated, structured representation:

```python
parsed = cantonese.parse_to_scheme("chēun", scheme_id="yale")
print(repr(parsed))
```

Output:

```python
Yale(
    initial='ch',
    nucleus_before_tone_diacritic='e',
    tone_diacritic='̄',
    nucleus_after_tone_diacritic='u',
    coda_vowel='',
    tone_h='',
    coda_consonant='n'
)
```

## 🔄 Conversion

All conversion methods return a `Result` object containing the converted representation and a directive indicating reversibility:

- `SchemeDirective.BIDIRECTIONAL` — The output can be losslessly converted back to the original input.
- `SchemeDirective.FORWARD` / `SchemeDirective.REVERSE` — The conversion is one-way.

### Intermediate to scheme

`convert_to_scheme()` converts an intermediate string into a scheme representation:

```python
converted = cantonese.convert_to_scheme("lɛːm˧˥", scheme_id="meyer_wempe")

print(str(converted.representation))  # Output: 'lém'
print(converted.directive)  # Output: SchemeDirective.BIDIRECTIONAL
```

### Scheme to intermediate

`convert_to_intermediate()` converts a scheme string into an intermediate representation:

```python
converted = cantonese.convert_to_intermediate("fei53", scheme_id="kuping")

print(str(converted.representation))  # Output: 'fei̯˥˧'
print(converted.directive)  # Output: SchemeDirective.REVERSE
```

### Scheme to scheme

`convert_scheme_to_scheme()` converts directly between two schemes:

```python
converted = cantonese.convert_scheme_to_scheme(
    "kwan53^1",
    from_scheme_id="kuping",
    to_scheme_id="jyutping",
)

print(str(converted.representation))  # Output: 'gwan1'
print(converted.directive)  # Output: SchemeDirective.FORWARD
```

## 📊 Generating syllable tables

> [!NOTE]
> Generating and validating the full dataset may take anywhere from a few seconds to a minute depending on your hardware, selected schemes, and exporter settings.

Yumcha can enumerate the valid syllable space defined by a language's phonology and generate corresponding representations across its registered schemes.

This is useful for:

- Inspecting the syllable inventory
- Comparing coverage across schemes
- Identifying combinations a scheme cannot represent
- Validating and reviewing scheme definitions

### Basic export

`export_language()` writes the syllable table to TSV files:

```python
from yumcha.exporters.tsv import export_language

cantonese = load_language("cantonese")
output_path = "/path/to/output/directory"

export_language(cantonese, output_path=output_path)
```

### Parallel export

> [!WARNING]
> Multiprocessing export can occasionally be unstable and raise errors. Re-running the export resolves the issue in most cases.

Import `export_language` from `yumcha.exporters.tsv.multiprocessing` for faster parallel export:

```python
from yumcha.exporters.tsv.multiprocessing import export_language

cantonese = load_language("cantonese")
output_path = "/path/to/output/directory"

export_language(cantonese, output_path=output_path)
```

### Selective export

You can export a subset of schemes by passing a list of scheme IDs to `schemes_to_load` in `load_language`:

```python
from yumcha.exporters.tsv import export_language
# or `from yumcha.exporters.tsv.multiprocessing import export_language`

cantonese = load_language("cantonese", schemes_to_load=["ile", "jyutping"])
output_path = "/path/to/output/directory"

export_language(cantonese, output_path=output_path)
```

### Tracking progress

> [!WARNING]
> Enabling a progress bar slightly reduces export speed.

You can pass a [`tqdm`](https://tqdm.github.io/)-compatible progress-bar wrapper to `progress_bar`. Yumcha includes a built-in `ProgressBar` wrapper for this purpose:

```python
from yumcha.utils.progress_bar import ProgressBar

cantonese = load_language("cantonese")
output_path = "/path/to/output/directory"

export_language(
    cantonese,
    output_path=output_path,
    progress_bar=ProgressBar,
    show_subprogress_bar=True,
    show_subprogress_desc=True,
)
```

## 🔤 Supported schemes

> [!NOTE]
> Supported scheme definitions strive to remain faithful to their original designs, but some features and edge cases are not yet implemented.
>
> Pre-generated syllable tables are available in the [`/docs/syllable_tables`](/docs/syllable_tables) directory. These tables are produced by `export_language()` and can be useful for reviewing scheme coverage.
>
> If you spot an error or discrepancy, please [open an issue](https://github.com/tommycs127/yumcha/issues/new). Any help is welcome and appreciated!

### Cantonese

| Scheme name                                     | Author(s)                                                                             | Example (`t͡sʰɵn˧˥`) | Scheme ID             | Note                                                                                                                                                                                                          | Reference                                                                                                                                                                                                        |
| ----------------------------------------------- | ------------------------------------------------------------------------------------- | ------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Braille                                         | _Unknown_                                                                             | `⠭⠎⠁`               | `braille`             |                                                                                                                                                                                                               | [World Braille Usage (3rd Edition) by UNESCO](https://web.archive.org/web/20140908010540/http://www.pharmabraille.com/LiteratureRetrieve.aspx?ID=122064)                                                         |
| Conway's Romanisation                           | [Conway Li](https://yawnoc.github.io/)                                                | `tsʻ_n2`            | `conway`              |                                                                                                                                                                                                               | [Conway's Romanisation for Cantonese](https://yawnoc.github.io/cantonese/conway-romanisation)                                                                                                                    |
| Hangul                                          | [Dr. Wong Tak-sum](http://wongtaksum.no-ip.info:81)                                   | `츈〯`              | `hangul`              | 1) Display may vary depending on Unicode combining character support.<br/>2) Light rising and light departing tones are displayed using independent characters because Unicode lacks right-side tone markers. | [“訓民粵音”──以諺文書寫廣州話之嘗試](http://wongtaksum.no-ip.info:81/index.files/WOC-9_abs.pdf) ([Archive](http://web.archive.org/web/20230522125939/http://wongtaksum.no-ip.info:81/index.files/WOC-9_abs.pdf)) |
| Institute of Language in Education (ILE) Scheme | Fr. Thomas Yu Ping-chiu (allegedly); revised by the ILE                               | `tsoen2`            | `ile`                 |                                                                                                                                                                                                               | [ILE romanization of Cantonese](https://en.wikipedia.org/wiki/ILE_romanization_of_Cantonese)                                                                                                                     |
| Jyutping                                        | The [Linguistic Society of Hong Kong](https://lshk.org/)                              | `ceon2`             | `jyutping`            |                                                                                                                                                                                                               | [Jyutping Cantonese Romanization Scheme](https://lshk.org/jyutping-scheme)                                                                                                                                       |
| Kuping                                          | [tommycs127](https://github.com/tommycs127)                                           | `tśeon35^2`         | `kuping`              |                                                                                                                                                                                                               | _[In preparation]_                                                                                                                                                                                               |
| Kuping (Alternative)                            | _Ditto_                                                                               | `ts'eon35^2`        | `kuping_alt`          | An alternative Kuping scheme designed for easier input.                                                                                                                                                       | _Ditto_                                                                                                                                                                                                          |
| Meyer–Wempe                                     | [Bernard F. Meyer](https://en.wikipedia.org/wiki/Bernard_F._Meyer), Theodore F. Wempe | `ts'ún`             | `meyer_wempe`         |                                                                                                                                                                                                               | [Meyer–Wempe](https://en.wikipedia.org/wiki/Meyer%E2%80%93Wempe)                                                                                                                                                 |
| Pênkyämp                                        | _Unknown_                                                                             | `cõnt`              | `penkyamp`            |                                                                                                                                                                                                               | [Penkyamp 方案](https://zh-yue.wikipedia.org/wiki/Penkyamp%E6%96%B9%E6%A1%88)                                                                                                                                    |
| Cantonese Transliteration Scheme                | The Guangdong Education department; revised by Rao Bing-cai                           | `cên2`              | `rao`                 |                                                                                                                                                                                                               | [Cantonese Transliteration Scheme](https://en.wikipedia.org/wiki/Cantonese_Transliteration_Scheme)                                                                                                               |
| Sidney Lau                                      | [Sidney Lau Sek-cheung](https://en.wikipedia.org/wiki/Sidney_Lau)                     | `chun2`             | `sidneylau`           | The tone marking system is not superscripted.                                                                                                                                                                 | [Sidney Lau Cantonese Romanization System](https://sidneylau.com/en/sidney-lau-cantonese-romanization-system-pronunciation-guide-initials.htm)                                                                   |
| S. L. Wong (Phonetic)                           | [Wong Shik-ling](https://en.wikipedia.org/wiki/Wong_Shik_Ling)                        | `ˊtsœn`             | `slwong_phonetic`     |                                                                                                                                                                                                               | [S. L. Wong (phonetic symbols)](<https://en.wikipedia.org/wiki/S._L._Wong_(phonetic_symbols)>)                                                                                                                   |
| S. L. Wong (Phonetic; numeral tone marking)     | _Ditto_ (except the tone marking system)                                              | `tsœn2`             | `slwong_phonetic_alt` | The numeral tone marking system is unofficial.                                                                                                                                                                | _Ditto_                                                                                                                                                                                                          |
| S. L. Wong (Romanization)                       | _Ditto_                                                                               | `ˊtseun`            | `slwong_roman`        |                                                                                                                                                                                                               | [S. L. Wong (romanisation)](<https://en.wikipedia.org/wiki/S._L._Wong_(romanisation)>)                                                                                                                           |
| S. L. Wong (Romanization; numeral tone marking) | _Ditto_ (except the tone marking system)                                              | `tseun2`            | `slwong_roman_alt`    | The numeral tone marking system is unofficial.                                                                                                                                                                | _Ditto_                                                                                                                                                                                                          |
| Standard Romanization                           | John Chalmers                                                                         | `ts'ún`             | `standard`            |                                                                                                                                                                                                               | [Standard Romanization](https://en.wikipedia.org/wiki/Standard_Romanization)                                                                                                                                     |
| X Romanization System                           | [Tenbeens](https://zh.wikipedia.org/wiki/User:Tenbeens/home)                          | `ts'eon`            | `x`                   | Forward conversion only.                                                                                                                                                                                      | [X 拼音](https://zh.wikipedia.org/wiki/User:Tenbeens/X%E6%8B%BC%E9%9F%B3)                                                                                                                                        |
| Yale                                            | Gerard P. Kok, Parker Po-fei Huang                                                    | `chéun`             | `yale`                |                                                                                                                                                                                                               | [Yale romanization of Cantonese](https://en.wikipedia.org/wiki/Yale_romanization_of_Cantonese)                                                                                                                   |
| Yựtyựt                                          | Sky Darmos                                                                            | `cởn`               | `yutyut`              |                                                                                                                                                                                                               | [Yựtyựt (越式粵拼)](https://www.omniglot.com/chinese/yutyu.htm)                                                                                                                                                  |

## ⚠️ Limitations

Yumcha currently has limitations at several different levels.

### Linguistic limitations

#### No Tone Sandhi

Tone sandhi depends on linguistic context, such as the surrounding phonological environment. Yumcha currently operates on individual representations and therefore does not model tone sandhi.

### Representational limitations

#### Information loss during conversion

Different schemes may preserve different amounts of phonological information.

For example, Sidney Lau distinguishes high-flat (`1°`) from high-falling (`1`), whereas Jyutping uses `1` for both. Converting from Sidney Lau to Jyutping therefore loses information:

![Information loss during conversion](/docs/media/readme/limitations-information-loss.svg)

Once that distinction has been lost, converting the Jyutping representation back to Sidney Lau cannot determine which original form was intended.

#### Unrepresentable syllables

A scheme may not have a representation for every phonological combination.

For example, S. L. Wong Romanization uses `eu` for `[yː]`, making `[ɛːu̯]` unrepresentable. Converting an input such as `deu6` (Jyutping) to S. L. Wong Romanization therefore produces no valid output.

### Implementation limitations

Some supported schemes are still incomplete. Their individual limitations are noted in the supported-schemes table above and in their scheme definitions.

## 🧩 Extending Yumcha

Yumcha is designed so that new languages and schemes can primarily be added through data definitions rather than changes to the conversion engine.

### Adding a language

A language definition describes its phonological structure, valid combinations, and available schemes.

See the [tutorial on adding a language](/docs/custom-phonology-and-schemes.md#3-writing-phonologytsv).

### Adding a scheme

A scheme definition describes its representation structure and the mapping between its symbols and the language's intermediate representation.

See the [tutorial on adding a custom scheme](/docs/custom-phonology-and-schemes.md#4-writing-schemestsv).

## 🛣️ Scheme Roadmap

### Cantonese

![Cantonese Phonology Progress](https://img.shields.io/badge/Phonology%20file-OK-green)
![Cantonese Progress](<https://img.shields.io/badge/Schemes-19%2F24_(79%25)-yellowgreen>)

- [x] Braille
- [x] Conway’s Romanisation
- [x] Hangul
- [x] Cantonese Transliteration Scheme
- [x] Institute of Language in Education Scheme
- [x] Jyutping
- [x] Kuping
- [x] Kuping (Alternative)
- [x] Meyer–Wempe
- [x] Pênkyämp
- [x] S. L. Wong (Romanization)
- [x] S. L. Wong (Romanization; numeral tone marking)
- [x] S. L. Wong (Phonetic)
- [x] S. L. Wong (Phonetic; numeral tone marking)
- [x] Sidney Lau
- [x] Standard Romanisation
- [x] X Romanization System
- [x] Yale
- [x] Yựtyựt
- [ ] [Barnett–Chao](https://en.wikipedia.org/wiki/Barnett%E2%80%93Chao_Romanisation)
- [ ] [~~Bopomofo (Zhuyin) by the Commission on the Unification of Pronunciation~~](https://zh.wikipedia.org/wiki/%E7%B2%B5%E8%AA%9E%E6%B3%A8%E9%9F%B3%E7%AC%A6%E8%99%9F)
  - Will not be implemented until Unicode supports the missing characters.
- [ ] [Bopomofo (Zhuyin) by the People's Government Culture and Education Department](https://en.wikipedia.org/wiki/Cantonese_bopomofo)
- [ ] [Chao](https://zh.wikipedia.org/wiki/%E7%B2%B5%E8%AA%9E%E7%BE%85%E9%A6%AC%E5%AD%97)
- [ ] [Hong Kong Government Cantonese Romanisation](https://en.wikipedia.org/wiki/Hong_Kong_Government_Cantonese_Romanisation)
- [ ] [Macau Government Cantonese Romanization](https://en.wikipedia.org/wiki/Macau_Government_Cantonese_Romanization)

### Mandarin

![Mandarin Phonology Progress](https://img.shields.io/badge/Phonology%20file-Pending-red)
![Mandarin Progress](<https://img.shields.io/badge/Schemes-0%2F7_(0%25)-red>)

- [ ] Bopomofo (Zhuyin)
- [ ] Gwoyeu Romatzyh
- [ ] Hanyu Pinyin
- [ ] Palladius (Cyrillization)
- [ ] Tongyong Pinyin
- [ ] Wade–Giles
- [ ] Yale

### Hokkien

![Hokkien Phonology Progress](https://img.shields.io/badge/Phonology%20file-Pending-red)
![Hokkien Progress](<https://img.shields.io/badge/Schemes-0%2F7_(0%25)-red>)

- [ ] Bbánlám pìngyīm
- [ ] Daī-ghî tōng-iōng pīng-im
- [ ] Modern Literal Taiwanese
- [ ] Pe̍h-ōe-jī
- [ ] Phofsit Daibuun
- [ ] Taiwanese Language Phonetic Alphabet
- [ ] Tâi-lô

## 🙏 Acknowledgments

This project implements transcription and phonetic standards developed by linguists and language communities, whose foundational work made this project possible.

## 📜 License

Yumcha is licensed under the [Apache License 2.0](LICENSE).
