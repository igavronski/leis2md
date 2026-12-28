#!/usr/bin/env bash
set -euo pipefail

TITLE=""
AUTHOR=""
COVER=""
GENCOVER=0
FILES=()

# --- 1. Parse arguments ---
while [[ $# -gt 0 ]]; do
    case "$1" in
        -t|--title)
            TITLE="${2:-}"
            shift 2
            ;;
        -a|--author)
            AUTHOR="${2:-}"
            shift 2
            ;;
        -c|--cover)
            COVER="${2:-}"
            shift 2
            ;;
        -g|--gencover)
            GENCOVER=1
            shift
            ;;
        -h|--help)
            cat <<EOF
Usage: $0 <files or pattern> [options]

Options:
  -t, --title TITLE      Book title
  -a, --author AUTHOR    Author name
  -c, --cover FILE       Existing cover image
  -g, --gencover         Generate a simple cover automatically
  -h, --help             Show this help

Examples:

  $0 *.md

  $0 *.md \\
      -t "Meu Livro" \\
      -a "João Silva"

  $0 *.md \\
      -t "Meu Livro" \\
      -a "João Silva" \\
      -c capa.jpg

  $0 *.md \\
      -t "Meu Livro" \\
      -a "João Silva" \\
      -g
EOF
            exit 0
            ;;
        *)
            FILES+=("$1")
            shift
            ;;
    esac
done

# --- 2. Check inputs ---
if [[ ${#FILES[@]} -eq 0 ]]; then
    echo "No files match the given patterns."
    exit 1
fi

hoje=$(date +%F)

# --- 3. Generate cover if requested ---
if [[ "$GENCOVER" -eq 1 ]]; then

    if [[ -z "$TITLE" ]]; then
        echo "Error: --gencover requires --title"
        exit 1
    fi

    if ! command -v magick >/dev/null 2>&1; then
        echo "Error: ImageMagick (magick) not found."
        exit 1
    fi

    COVER="generated-cover.jpg"

    magick \
        -size 1600x2560 \
        xc:white \
        -gravity center \
        -fill black \
        -font DejaVu-Serif \
        -interline-spacing 25 \
        -pointsize 120 \
        -annotate +0-250 "$(fold -s -w 22 <<< "$TITLE")" \
        -pointsize 90 \
        -annotate +0+550 "$AUTHOR" \
        "$COVER"

    echo "Generated cover: $COVER"
fi

# --- 4. Configure pandoc cover ---
PANDOC_COVER_ARGS=()

if [[ -n "$COVER" ]]; then
    if [[ ! -f "$COVER" ]]; then
        echo "Cover image not found: $COVER"
        exit 1
    fi

    PANDOC_COVER_ARGS+=(--epub-cover-image="$COVER")
fi

# --- 5. Convert files ---
for md in "${FILES[@]}"; do

    base="${md%.md}"
    epub="${base}.epub"

    if [[ -n "$TITLE" ]]; then
        title="$TITLE"
    else
        title="$base"
    fi

    echo "Converting: $md -> $epub"

    pandoc "$md" \
        -o "$epub" \
        --toc \
        --toc-depth=6 \
        --metadata title="$title" \
        --metadata author="$AUTHOR" \
        --metadata date="$hoje" \
        --metadata lang="pt-BR" \
        "${PANDOC_COVER_ARGS[@]}"
done

echo
echo "Done."

if [[ "$GENCOVER" -eq 1 ]]; then
    echo "Generated cover kept as: $COVER"
fi
