# radiotest.sh – tries every radio station you have turned on, one after another, and writes down how it went.
# For Emkay Terminal (https://github.com/emkay-voice/terminal), in Emkay or on any OpenVoiceOS:
#
#   mkdir -p ~/radiotest && cd ~/radiotest
#   curl -o radiotest.sh https://raw.githubusercontent.com/emkay-voice/ovos-media-provider-radio/main/tools/radiotest.sh
#   curl -o radiotest.py https://raw.githubusercontent.com/emkay-voice/ovos-media-provider-radio/main/tools/radiotest.py
#
#   sh radiotest.sh           each plays for two seconds, then the next
#   sh radiotest.sh ear       you listen: Enter when you hear it, n when you don't, q to stop
#   sh radiotest.sh auto all  also the stations you haven't added (they may not be found)
#   sh radiotest.sh accept    turns on every provider you have installed: only when you have read their terms
#
# The result is in ~/radiotest/result.md, and each sentence's x-ray in ~/radiotest/result.jsonl.
P=~/radiotest/radiotest.py
if [ "$1" = accept ]; then
  python $P accept
  exit
fi
python $P start $2
n="$(python $P count)"
i=0
while [ $i -lt $n ]; do
  python $P begin $i
  s="$(python $P sentence $i)"
  xray "$s" > ~/radiotest/xray.txt
  st=none
  t=0
  while [ $t -lt 25 ]; do
    st="$(python $P state)"
    if [ "$st" != none ]; then break; fi
    sleep 1
    t=$((t + 1))
  done
  xray --json > ~/radiotest/xray.json
  a=-
  if [ "$1" = ear ]; then
    a=
    read -p "   $st – hear it? [Enter/n/q] " a
  else
    sleep 2
  fi
  if [ "$a" = q ]; then break; fi
  python $P save $i "$a"
  python $P quiet
  sleep 1
  i=$((i + 1))
done
python $P quiet
python $P report
echo "All of it: ~/radiotest/result.md  (download ~/radiotest/result.md, or: cat ~/radiotest/result.md | clip)"
