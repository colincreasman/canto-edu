# Sentence Builder word list

Typed words for the app's Sentence Builder. The `Slot` column is the word's type
in the book's sentence skeleton (Chapter 6):

    [Subject] [Time] [hai2 + Place] [Verb] [Aspect] [Object] [Particle]

`Info` holds `key=value` pairs separated by `;`:

- SUBJ `person` — 1s, 2s, 3s, 1p, 2p, 3p (for the English agreement only).
- TIME `tense` — past, now, future, neutral or habit; the builder uses it to catch clashes such as {咗|zo2} with {聽日|ting1 jat6}.
- PLACE `at` / `to` — English phrases for "at the place" and "to the place".
- VERB `forms` — English base, -s, past, past participle, -ing. `obj` — which object classes fit.
  `vo` marks a verb-object pair ({返工|faan1 gung1}) and holds the English for the built-in object;
  `split` is how many characters belong to the verb, so the aspect markers can slip inside ({返咗工|faan1 zo2 gung1}).
  `motion=1` verbs take the place straight after them ({去超市|heoi3 ciu1 si5}). `stative=1` verbs describe a
  state and take no aspect flag. `copula` is `hai` for {係|hai6} or `jau` for {有|jau5}. `been` overrides the
  participle after the experience marker ({去過|heoi3 gwo3} = "have been to").
- OBJ `class` — food, soup, drink, thing, show, music, role.

## Who

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| ngo5 | 我 | SUBJ | I | person=1s |
| nei5 | 你 | SUBJ | you | person=2s |
| keoi5 | 佢 | SUBJ | he/she | person=3s |
| ngo5 dei6 | 我哋 | SUBJ | we | person=1p |
| nei5 dei6 | 你哋 | SUBJ | you (all) | person=2p |
| keoi5 dei6 | 佢哋 | SUBJ | they | person=3p |
| ngo5 lou5 po4 | 我老婆 | SUBJ | my wife | person=3s |
| ngoi6 mou2 | 外母 | SUBJ | my mother-in-law | person=3s |
| ngoi6 fu2 | 外父 | SUBJ | my father-in-law | person=3s |
| maa4 maa1 | 媽媽 | SUBJ | Mum | person=3s |
| baa4 baa1 | 爸爸 | SUBJ | Dad | person=3s |
| ngo5 go3 zai2 | 我個仔 | SUBJ | my son | person=3s |
| ngo5 go3 neoi2 | 我個女 | SUBJ | my daughter | person=3s |
| ni1 go3 | 呢個 | SUBJ | this one | person=3s; thing=1 |
| di1 sung3 | 啲餸 | SUBJ | the food | person=3s; thing=1 |

## When

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| gam1 jat6 | 今日 | TIME | today | tense=neutral |
| ting1 jat6 | 聽日 | TIME | tomorrow | tense=future |
| cam4 jat6 | 尋日 | TIME | yesterday | tense=past |
| ji4 gaa1 | 而家 | TIME | now | tense=now |
| tau4 sin1 | 頭先 | TIME | a moment ago | tense=past |
| dang2 zan6 | 等陣 | TIME | in a bit | tense=future |
| gam1 maan5 | 今晚 | TIME | tonight | tense=future |
| sing1 kei4 jat6 | 星期日 | TIME | on Sunday | tense=neutral |
| zau1 mut6 | 週末 | TIME | at the weekend | tense=neutral |
| mui5 jat6 | 每日 | TIME | every day | tense=habit |
| soeng6 go3 lai5 baai3 | 上個禮拜 | TIME | last week | tense=past |
| haa6 go3 lai5 baai3 | 下個禮拜 | TIME | next week | tense=future |

## Where

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| uk1 kei2 | 屋企 | PLACE | home | at=at home; to=home |
| ngoi6 mou2 uk1 kei2 | 外母屋企 | PLACE | my in-laws' place | at=at my in-laws' place; to=to my in-laws' place |
| gung1 si1 | 公司 | PLACE | the office | at=at the office; to=to the office |
| cyu4 fong2 | 廚房 | PLACE | the kitchen | at=in the kitchen; to=to the kitchen |
| zau2 lau4 | 酒樓 | PLACE | the dim sum restaurant | at=at the dim sum restaurant; to=to the dim sum restaurant |
| caan1 teng1 | 餐廳 | PLACE | a restaurant | at=at a restaurant; to=to a restaurant |
| ciu1 si5 | 超市 | PLACE | the supermarket | at=at the supermarket; to=to the supermarket |
| si5 coeng4 | 市場 | PLACE | the market | at=at the market; to=to the market |
| gung1 jyun2 | 公園 | PLACE | the park | at=at the park; to=to the park |
| ji1 jyun2 | 醫院 | PLACE | the hospital | at=at the hospital; to=to the hospital |
| hoeng1 gong2 | 香港 | PLACE | Hong Kong | at=in Hong Kong; to=to Hong Kong |
| jyut6 naam4 | 越南 | PLACE | Vietnam | at=in Vietnam; to=to Vietnam |
| gaa1 naa4 daai6 | 加拿大 | PLACE | Canada | at=in Canada; to=to Canada |

## Doing

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| sik6 | 食 | VERB | eat | forms=eat,eats,ate,eaten,eating; obj=food,thing |
| jam2 | 飲 | VERB | drink | forms=drink,drinks,drank,drunk,drinking; obj=drink,soup,thing |
| zyu2 | 煮 | VERB | cook | forms=cook,cooks,cooked,cooked,cooking; obj=food,soup |
| maai5 | 買 | VERB | buy | forms=buy,buys,bought,bought,buying; obj=food,drink,thing |
| tai2 | 睇 | VERB | watch | forms=watch,watches,watched,watched,watching; obj=show |
| teng1 | 聽 | VERB | listen to | forms=listen to,listens to,listened to,listened to,listening to; obj=music |
| zung1 ji3 | 鍾意 | VERB | like | forms=like,likes,liked,liked,liking; obj=food,drink,soup,show,music,thing; stative=1 |
| jiu3 | 要 | VERB | want | forms=want,wants,wanted,wanted,wanting; obj=food,drink,soup,thing; stative=1 |
| jau5 | 有 | VERB | have | forms=have,has,had,had,having; obj=food,drink,soup,thing; copula=jau |
| hai6 | 係 | VERB | be | obj=role; copula=hai |
| heoi3 | 去 | VERB | go | forms=go,goes,went,gone,going; motion=1; been=been |
| faan1 | 返 | VERB | go back | forms=go back,goes back,went back,gone back,going back; motion=1; been=been back |
| lai4 | 嚟 | VERB | come | forms=come,comes,came,come,coming; motion=1 |
| sik6 faan6 | 食飯 | VERB | eat (a meal) | forms=eat,eats,ate,eaten,eating; vo=; split=1 |
| jam2 caa4 | 飲茶 | VERB | have dim sum | forms=have,has,had,had,having; vo=dim sum; split=1 |
| zyu2 faan6 | 煮飯 | VERB | cook (a meal) | forms=cook,cooks,cooked,cooked,cooking; vo=; split=1 |
| sai2 wun2 | 洗碗 | VERB | wash the dishes | forms=wash,washes,washed,washed,washing; vo=the dishes; split=1 |
| sai2 saam1 | 洗衫 | VERB | do the laundry | forms=do,does,did,done,doing; vo=the laundry; split=1 |
| maai5 sung3 | 買餸 | VERB | buy groceries | forms=buy,buys,bought,bought,buying; vo=groceries; split=1 |
| faan1 gung1 | 返工 | VERB | go to work | forms=go,goes,went,gone,going; vo=to work; split=1 |
| fong3 gung1 | 放工 | VERB | finish work | forms=finish,finishes,finished,finished,finishing; vo=work; split=1 |
| zou6 je5 | 做嘢 | VERB | work | forms=work,works,worked,worked,working; vo=; split=1 |
| fan3 gaau3 | 瞓覺 | VERB | sleep | forms=sleep,sleeps,slept,slept,sleeping; vo=; split=1 |
| cung1 loeng4 | 沖涼 | VERB | shower | forms=shower,showers,showered,showered,showering; vo=; split=1 |
| tai2 hei3 | 睇戲 | VERB | see a movie | forms=see,sees,saw,seen,seeing; vo=a movie; split=1 |
| haang4 gaai1 | 行街 | VERB | go out | forms=go,goes,went,gone,going; vo=out; split=1 |
| king1 gai2 | 傾偈 | VERB | chat | forms=chat,chats,chatted,chatted,chatting; vo=; split=1 |
| daa2 din6 waa2 | 打電話 | VERB | phone | forms=call,calls,called,called,calling; vo=; split=1 |
| daa2 maa4 zoek2 | 打麻雀 | VERB | play mahjong | forms=play,plays,played,played,playing; vo=mahjong; split=1 |
| zaa1 ce1 | 揸車 | VERB | drive | forms=drive,drives,drove,driven,driving; vo=; split=1 |
| hok6 gwong2 dung1 waa2 | 學廣東話 | VERB | learn Cantonese | forms=learn,learns,learned,learned,learning; vo=Cantonese; split=1 |
| waan2 jam1 ngok6 | 玩音樂 | VERB | play music | forms=play,plays,played,played,playing; vo=music; split=1 |

## Describing

Adjectives work like verbs: no {係|hai6}. The builder adds the default {好|hou2} in plain statements.

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| mong4 | 忙 | ADJ | busy | |
| gui6 | 攰 | ADJ | tired | |
| tou5 ngo6 | 肚餓 | ADJ | hungry | |
| baau2 | 飽 | ADJ | full | |
| hoi1 sam1 | 開心 | ADJ | happy | |
| dak1 haan4 | 得閒 | ADJ | free | |
| hou2 sik6 | 好食 | ADJ | tasty | |
| jit6 | 熱 | ADJ | hot | |
| dung3 | 凍 | ADJ | cold | |
| gan2 zoeng1 | 緊張 | ADJ | nervous | |
| syu1 fuk6 | 舒服 | ADJ | comfortable | |
| dak1 ji3 | 得意 | ADJ | cute | |
| gwai3 | 貴 | ADJ | expensive | |
| peng4 | 平 | ADJ | cheap | |

## Things

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| faan6 | 飯 | OBJ | rice | class=food |
| min6 | 麵 | OBJ | noodles | class=food |
| zuk1 | 粥 | OBJ | congee | class=food |
| dim2 sam1 | 點心 | OBJ | dim sum | class=food |
| jyu2 | 魚 | OBJ | fish | class=food |
| gai1 | 雞 | OBJ | chicken | class=food |
| ngau4 juk6 | 牛肉 | OBJ | beef | class=food |
| coi3 | 菜 | OBJ | vegetables | class=food |
| caang2 | 橙 | OBJ | oranges | class=food |
| tong1 | 湯 | OBJ | soup | class=soup |
| caa4 | 茶 | OBJ | tea | class=drink |
| seoi2 | 水 | OBJ | water | class=drink |
| gaa3 fe1 | 咖啡 | OBJ | coffee | class=drink |
| be1 zau2 | 啤酒 | OBJ | beer | class=drink |
| je5 | 嘢 | OBJ | something | class=food,drink,thing |
| din6 si6 | 電視 | OBJ | TV | class=show |
| din6 jing2 | 電影 | OBJ | a film | class=show |
| go1 | 歌 | OBJ | music | class=music |
| gung1 cing4 si1 | 工程師 | OBJ | an engineer | class=role |
| ji1 sang1 | 醫生 | OBJ | a doctor | class=role |
| lou5 si1 | 老師 | OBJ | a teacher | class=role |
| hok6 saang1 | 學生 | OBJ | a student | class=role |

## Built-in words

The builder adds these itself; they are listed so their readings are checked.

| Jyutping | Cantonese | Slot | English | Info |
|---|---|---|---|---|
| hai2 | 喺 | FUNC | at (before a place) | |
| hou2 | 好 | FUNC | default "very" before adjectives | |
| m4 | 唔 | FUNC | not | |
| mou5 | 冇 | FUNC | didn't, don't have | |
| mei6 | 未 | FUNC | not yet; "yet?" at the end of a question | |
| m4 hou2 | 唔好 | FUNC | don't, let's not | |
| jau5 mou5 | 有冇 | FUNC | did...? have...? | |
| hai6 mai6 | 係咪 | FUNC | is it that...? | |
| zo2 | 咗 | FUNC | done | |
| gwo3 | 過 | FUNC | ever, have done before | |
| gan2 | 緊 | FUNC | in progress | |
| aa3 | 呀 | FUNC | softener, question ending | |
| laa1 | 啦 | FUNC | let's, go on | |
| laa3 | 喇 | FUNC | now, already | |
| gaa3 | 㗎 | FUNC | explaining | |
| me1 | 咩 | FUNC | really? | |

<!-- allow: 母=mou2, 父=fu2, 女=neoi2, 魚=jyu2, 雀=zoek2 -->
