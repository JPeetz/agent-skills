#!/usr/bin/env bash
# detect-slop.sh — dependency-free pattern detector for unslop-anything.
#
# Reads code, not screens. A hit is a lead: open the file and confirm it before
# reporting it. Most task-path, truthfulness, and new-default tells cannot be
# seen in code at all, so a clean run is not a clean product.
#
# Usage:
#   ./detect-slop.sh <dir|file> [more...]
#   ./detect-slop.sh --json src/
#   ./detect-slop.sh --platform web|mobile|universal src/
#   ./detect-slop.sh --list-rules
#
# Exit codes: 0 no hits, 2 hits found, 1 error or nothing scannable.

set -u

PLATFORM="universal"
JSON=0
LIST=0
TARGETS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --json) JSON=1 ;;
    --list-rules) LIST=1 ;;
    --platform)
      shift
      PLATFORM="${1:-universal}"
      case "$PLATFORM" in
        web|mobile|universal) ;;
        *) echo "detect-slop: unknown platform '$PLATFORM'" >&2; exit 1 ;;
      esac
      ;;
    -h|--help)
      sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    -*) echo "detect-slop: unknown flag '$1'" >&2; exit 1 ;;
    *) TARGETS[${#TARGETS[@]}]="$1" ;;
  esac
  shift
done

# Rule line format: id | scope (all|web|mobile) | fix | extended regex
RULES='
slop-gradient|all|Replace the decorative gradient with a flat or token-backed surface.|linear-gradient\([^)]*(purple|violet|indigo)|(from|via|to)-(purple|violet|indigo|fuchsia)-[0-9]{3}
template-theme|mobile|Replace the template seed color with the product palette.|Colors\.deepPurple|Purple40
default-accent|all|Confirm the accent is the real brand; otherwise use the project token.|#4[fF]46[eE]5|#7[cC]3[aA][eE][dD]|bg-(indigo|violet|purple)-[0-9]{3}
gradient-text|all|Gradient text adds noise; use a solid text token.|background-clip:[[:space:]]*text|bg-clip-text
glow-shadow|all|Remove the colored glow; use elevation from the design system.|shadow-(purple|violet|indigo)-[0-9]{3}
sparkle-icon|all|Replace the AI sparkle affordance with a labeled, discoverable control.|<Sparkles|sparkles?\b
emoji-icon|all|Emoji standing in for an icon; use the platform icon set.|>(😀|✨|🔥|🚀|⚡|🎉|💡)
nested-cards|all|Remove the inner container; group with spacing and hierarchy.|<Card[^>]*>[[:space:]]*<Card[^>]*>
static-badge|all|A badge nothing ever turns off is decoration; bind it to state or remove it.|>(New|Beta|Hot|Soon)<
icon-tile|all|An icon in a tinted square on every row is the new default; show the icon plain.|rounded-(lg|xl|2xl)[^\"]*bg-(slate|gray|zinc|blue|indigo)-(50|100)
edge-stripe|all|The colored edge stripe is decorative unless it marks a real callout or status.|border-l-4[^\"]*border-(blue|indigo|violet|emerald)-[0-9]{3}
decorative-numbering|all|Numbers over items that are not steps; remove them.|>0[1-9]<[[:space:]]*<h[1-6]
status-dot|all|A dot must carry status the user acts on, with a text or shape backup.|(w|h)-(1\.5|2)[^\"]*rounded-full[^\"]*bg-(green|red|emerald|amber)-[0-9]{3}
tracked-caps-label|all|Small tracked capitals over every section is a template tell; use sentence case.|tracking-(wide|wider|widest)[^\"]*uppercase|uppercase[^\"]*tracking-(wide|wider|widest)|text-transform:[[:space:]]*uppercase
accent-word|all|One word of a heading in the accent color; use weight, not color, for emphasis.|<em[^>]*class=\"[^\"]*text-(blue|indigo|violet|primary)
template-punctuation|all|The arrow glued to every label is decoration; keep it only where direction matters.|(Learn more|Read more|Get started|Continue)[[:space:]]*(→|&rarr;)
default-font|all|Inter is the default web font of generated UIs; use the brand or platform face.|font-family:[[:space:]]*.?Inter|font-\[Inter\]
heavy-weight|all|Black weight on headings and labels; use two weights from the scale.|font-(black|extrabold)|font-weight:[[:space:]]*(800|900)
off-grid-spacing|all|Off-grid spacing; use the project spacing scale.|(m|p)[trblxy]?-\[[0-9]+px\]|gap-\[[0-9]+px\]
token-sprawl|all|Radius or spacing picked off a scale; pull it from the token steps.|rounded-\[(9|10|11|12|14)px\]
buzzword-copy|all|Replace hype with what the product actually does.|Unlock your potential|seamless|effortless|supercharge|all in one place
welcome-back|all|The greeting taking prime screen space; lead with the task.|Welcome back!
oops-error|all|Name the cause and the next step.|Oops!?[[:space:]]*(Something went wrong)?
vague-button|all|Use a verb that says what happens.|>(Submit|OK|Continue)<
narrated-ui|all|Stop narrating the interface; label the control and let it work.|Click the (button|link) below|Use the form above|This chart shows
reassurance-note|all|Put the real policy where the user decides, not under every button.|No credit card required|Cancel anytime|No spam, ever
staccato-slogan|all|One-word sentences as a slogan; state what the product does in one sentence.|>[A-Z][a-z]+\. [A-Z][a-z]+\. [A-Z][a-z]+\.
em-dash|all|Em dash joining short interface copy; use a period or comma.|—[^—]{1,40}—
drawer-nav|mobile|A drawer hiding the few top destinations; use tabs.|DrawerNavigation|NavigationDrawer|(menu|hamburger)[_-]?(icon|button)
breadcrumbs-in-app|mobile|Breadcrumbs belong on the web; use the platform navigation stack.|[Bb]readcrumb
hover-only|web|Hover-only affordance; provide a focus and touch path.|onMouseEnter|group-hover:
back-gesture|mobile|A hand-built back button can break native back; keep the platform gesture.|navigationBarBackButtonHidden|setDisplayHomeAsUpEnabled
keyboard-cover|mobile|Check that the keyboard does not cover the focused field.|ignoreSafeArea\(\.keyboard\)|ignoresSafeArea\(\.keyboard\)
safe-area-off|mobile|Content under the notch, home indicator, or system bars; respect safe areas.|windowInsets
unvirtualized-list|all|A long list rendered row by row; virtualize it.|\.map\([^)]*=>[[:space:]]*<|v-for=|for \([^)]*\)[[:space:]]*\{
entrance-everywhere|all|Every element animating in on mount; animate only what explains a change.|animate-in|fade-in|initial=\{\{[[:space:]]*opacity:[[:space:]]*0
transition-all|all|Transition on every property; name the properties that change.|transition-all|transition:[[:space:]]*all
hover-scale|all|Cards growing on hover is decorative motion; remove it.|hover:scale-|whileHover=\{\{[[:space:]]*scale
decorative-pulse|all|Infinite pulse or bounce on decoration; keep motion only where it explains state.|animate-pulse|animate-bounce
animate-layout|all|Animated layout properties re-layout every frame; animate transform and opacity.|transition-(width|height|top|left)
count-up|all|A stat counting from zero on load; show the value.|[Cc]ountUp
fixed-text-size|all|Fixed sizes that clip at large text; use relative units and scaling.|font-size:[[:space:]]*[0-9]+px|fixedSize\(horizontal
placeholder-content|all|Placeholder content left in a shipped screen; mark or replace it.|Lorem ipsum|John Doe|Acme Inc|placeholder\.com|randomuser\.me
invented-stat|all|Social proof nobody supplied; remove it until it is real.|(Trusted by|Loved by)[[:space:]]*[0-9,]+\+|10x faster
unverified-claim|all|A claim the code cannot back; remove it.|99\.9% uptime|#1 (app|platform)
'

if [ "$LIST" = "1" ]; then
  printf '%-24s %-8s %s\n' "RULE" "SCOPE" "FIX"
  printf '%s\n' "$RULES" | while IFS='|' read -r id scope fix _regex; do
    [ -z "${id:-}" ] && continue
    printf '%-24s %-8s %s\n' "$id" "$scope" "$fix"
  done
  exit 0
fi

if [ ${#TARGETS[@]} -eq 0 ]; then
  echo "detect-slop: no target given (try . or src/)" >&2
  exit 1
fi

for t in "${TARGETS[@]}"; do
  if [ ! -e "$t" ]; then
    echo "detect-slop: no such path '$t'" >&2
    exit 1
  fi
done

if ! command -v grep >/dev/null 2>&1; then
  echo "detect-slop: grep not available" >&2
  exit 1
fi

INCLUDES="--include=*.swift --include=*.m --include=*.mm --include=*.kt --include=*.kts --include=*.java --include=*.xml --include=*.js --include=*.jsx --include=*.ts --include=*.tsx --include=*.vue --include=*.svelte --include=*.astro --include=*.html --include=*.htm --include=*.css --include=*.scss --include=*.dart --include=*.json"
EXCLUDES="--exclude-dir=node_modules --exclude-dir=Pods --exclude-dir=vendor --exclude-dir=build --exclude-dir=dist --exclude-dir=generated --exclude-dir=coverage --exclude-dir=DerivedData --exclude-dir=.git --exclude-dir=.next --exclude-dir=.nuxt --exclude-dir=www --exclude=*.min.js --exclude=*.d.ts --exclude=*.test.* --exclude=*.spec.* --exclude=*.stories.*"

HITS="${TMPDIR:-/tmp}/unslop-hits.$$"
: > "$HITS"
trap 'rm -f "$HITS"' EXIT

# Collect id<TAB>file<TAB>line. The id travels with each hit so the report can
# cite it; grep itself only answers yes or no.
printf '%s\n' "$RULES" | while IFS='|' read -r id scope _fix regex; do
  [ -z "${id:-}" ] && continue
  case "$scope" in
    web) [ "$PLATFORM" = "mobile" ] && continue ;;
    mobile) [ "$PLATFORM" = "web" ] && continue ;;
  esac
  # shellcheck disable=SC2086
  grep -rnE $INCLUDES $EXCLUDES -- "$regex" "${TARGETS[@]}" 2>/dev/null |
    while IFS= read -r hit; do
      file=${hit%%:*}
      rest=${hit#*:}
      line=${rest%%:*}
      printf '%s\t%s\t%s\n' "$id" "$file" "$line" >> "$HITS"
    done
done

COUNT=$(wc -l < "$HITS" | tr -d ' ')

if [ "$COUNT" = "0" ]; then
  if [ "$JSON" = "1" ]; then
    printf '{"platform":"%s","findingCount":0,"findings":[]}\n' "$PLATFORM"
  else
    echo "unslop-anything: no hits. This is not a clean review: most task-path, truth, and new-default tells cannot be seen in code."
  fi
  exit 0
fi

if [ "$JSON" = "1" ]; then
  printf '{"platform":"%s","findingCount":%s,"findings":[' "$PLATFORM" "$COUNT"
else
  printf 'unslop-anything: %s finding(s) on platform=%s\n\n' "$COUNT" "$PLATFORM"
fi

n=0
TAB=$(printf '\t')
while IFS="$TAB" read -r id file line; do
  n=$((n + 1))
  text=$(sed -n "${line}p" "$file" 2>/dev/null | sed 's/^[[:space:]]*//; s/[[:space:]]*$//' | cut -c1-140)
  if [ "$JSON" = "1" ]; then
    esc=$(printf '%s' "$text" | sed 's/\\/\\\\/g; s/"/\\"/g; s/\t/ /g')
    fesc=$(printf '%s' "$file" | sed 's/\\/\\\\/g; s/"/\\"/g')
    [ "$n" -gt 1 ] && printf ','
    printf '{"rule":"%s","file":"%s","line":%s,"text":"%s"}' "$id" "$fesc" "$line" "$esc"
  else
    printf '%s:%s  [%s]  %s\n' "$file" "$line" "$id" "$text"
  fi
done < "$HITS"

[ "$JSON" = "1" ] && printf ']}\n'
exit 2
