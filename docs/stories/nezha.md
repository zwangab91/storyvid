# 哪吒闹海 (Nezha Stirs the Sea)

Long film, Chinese with English captions. Manuscript `paperwing/runs/nezha_long_zh.txt`, captions
`paperwing/runs/nezha_long_zh.en.txt`. Kind: Chinese myth, told in the voice of a 神魔小说 (a storyteller's 话说). House
look: `chinese`.

## Sources

All from Chinese Wikisource (zh.wikisource.org), read on 2026-12-29.

1. **《封神演义》 (陈仲琳, Ming, 16th century), 第十二回, 第十三回, 第十四回** (Wikisource 封神演義/卷012 to 卷014). Read whole,
   twice. The authority for everything up to the golden pagoda.
2. **The same novel, later chapters**: 第十五回, 三十四回, 三十六回, 六十四回, 六十五回, 七十六回, 九十八回, 一百回. The passages on 哪吒 and
   李靖 read, not the whole chapters (the fact-checker read 第六十五回 and 第七十六回 whole). 第七十六回 gives the last scene,
   第三十四回 his clothes after the lotus. To find out how father and son
   get on after the pagoda, chapters 15 to 100 were downloaded and searched for every place where the two names, or the
   word 父親, come close together. They were searched, not read through.
3. **《西游记》 (1592), 第四回 and 第八十三回**: only to see where the same boy would clash with the Monkey King series.
   Nothing in the film comes from it.

The source folder holds them as `fengshen_12-14.txt`, `fengshen_15_98.txt`, `fengshen_later_34_36_64_65_76_100.txt` and
`xiyouji_4_83.txt`.
Four more chapters are named below for a look or a size (第三十一回, 四十五回, 五十二回, and 三十八回 for the 鞭). The fact-checker
read those passages on Wikisource; they are not in the source folder, so `facts.py` does not check them.
No film, series or modern retelling was consulted for the text.

## Facts

| id | fact | the book's words | where |
|---|---|---|---|
| F1 | 李靖 is the commander of 陈塘关 | 話說陳塘關有一總兵官，姓李，名靖 | 封神演义 第十二回 |
| F2 | His wife, 殷夫人, has carried the child for three years and six months | 殷夫人後又懷孕在身，已及三年零六個月，倘不生產 | 第十二回 |
| F3 | 李靖 says the child is a demon or a monster | 孕懷三載有餘，尚不降生，非妖即怪 | 第十二回 |
| F4 | Past the third watch of the night: red light fills the room, and a ball of flesh spins like a wheel | 當晚夜至三更…只見房裏一團紅氣，滿屋異香。有一肉毬，滴溜溜圓轉如輪 | 第十二回 |
| F5 | He strikes the ball with his sword; it opens and a child jumps out, his face white as powder | 望肉毬上一劍砍去，劃然有聲。分開肉毬，跳出一個小孩兒來，滿地紅光，面如傅粉 | 第十二回 |
| F6 | A gold bracelet on his right hand, a red silk round his belly | 右手套一金鐲，肚腹上圍著一塊紅綾，金光射目 | 第十二回 |
| F7 | He is 灵珠子, the Spirit Pearl, come down to earth | 靈珠子化身 | 第十二回 |
| F8 | He runs about the floor; his father picks him up and sees a good child, and can't bear to harm him | 見一孩兒滿地上跑。李靖駭異，上前一把抱將起來，分明是個好孩子，又不忍作為妖怪壞他性命 | 第十二回 |
| F9 | The bracelet is the 乾坤圈, the red silk the 混天绫 | 金鐲是「乾坤圈」，紅綾名曰「混天綾。」 | 第十二回 |
| F10 | 太乙真人 comes the next day | 卻說次日…貧道乃乾元山金光洞太乙真人是也。聞得將軍生了公子，特來賀喜 | 第十二回 |
| F11 | He names the boy and takes him as his pupil | 待貧道與他起個名，就與貧道做個徒弟…取名叫做『哪吒』 | 第十二回 |
| F12 | He is seven, six 尺 tall; it is the fifth month, and hot | 哪吒年方七歲，身長六尺。時逢五月，天氣炎熱 | 第十二回 |
| F13 | He asks his mother to let him play outside the pass; she tells him to be quick | 孩兒要出關外閑翫一會…不可貪玩，快去快來 | 第十二回 |
| F14 | He sits on a stone by the willow river and washes with the seven-尺 sash | 脫了衣裳，坐在石上，把七尺混天綾放在水裏，蘸水洗澡 | 第十二回 |
| F15 | He does not know that the river opens on the Eastern Sea | 不知這河是九灣河，是東海口上 | 第十二回 |
| F16 | The water turns red; the sash shakes the rivers, and the Crystal Palace rattles | 把水俱映紅了。擺一擺，江河晃動，搖一搖，乾坤動撼。那哪吒洗澡，不覺那水晶宮已愰的亂響 | 第十二回 |
| F17 | The yaksha: a face blue as indigo, hair red as cinnabar, a huge mouth with fangs, a great axe | 面如藍靛，發似硃砂，巨口獠牙，手持大斧 | 第十二回 |
| F18 | He shouts to know what is shaking the palace; the boy calls him a beast, and that makes him furious | 夜叉分水，大叫曰：「那孩子將甚麼作怪東西，把河水映紅，宮殿搖動？」…你那畜生，是個甚麼東西，也說話？」夜叉大怒 | 第十二回 |
| F19 | The yaksha strikes first; the ring, thrown up, falls on his head and kills him | 望哪吒頂上一斧劈來…把右手套的乾坤圈望空中一舉…正落在夜叉頭上…即死於岸上 | 第十二回 |
| F20 | 哪吒 laughs that his ring is dirty | 哪吒笑曰：「把我的乾坤圈都污了。」 | 第十二回 |
| F21 | The Dragon King's third son rides out through the waves on a water beast with a halberd | 只見龍王三太子敖丙出來…上了逼水獸，提畫杆戟，逕出水晶宮來。分開水勢，浪如山倒 | 第十二回 |
| F22 | The boy says that he did it, and that it doesn't matter | 哪吒曰：「是我。」…他來罵我，我打死了他，也無妨 | 第十二回 |
| F23 | The prince strikes first; the sash pulls him down, the ring strikes, and he lies there as a dragon | 又一戟刺來。哪吒急了，把七尺混天綾望空一展…將三太子裹下逼水獸來…把三太子的元身打出，是一條龍，在地上挺直。哪吒曰：「打出這小龍的本像來了 | 第十二回 |
| F24 | He takes the dragon's sinew to make a cord for his father's armour | 把他的筋抽去，做一條龍筋絛與俺父親束甲 | 第十二回 |
| F25 | The Dragon King is 李靖's old friend | 吾與你也有一拜之交…有故人敖光拜訪 | 第十二回 |
| F26 | He comes that same day, in the shape of a scholar | 隨化一秀士，逕往陳塘關來 | 第十二回 |
| F27 | He accuses the boy, and his heart aches as he speaks | 又將我第三太子打死，還把他筋都抽了來。……」敖光說至此，不覺心酸，勃然大怒 | 第十二回 |
| F28 | 李靖 does not believe it | 三子七歲，大門不出，從何處做出這等大事來 | 第十二回 |
| F29 | He goes to the back garden and finds the boy in the 海棠轩 | 李靖逕進後園來叫…李靖逕走到海棠軒來 | 第十二回 |
| F30 | 哪吒 is making the cord there: dragon sinew is the most precious | 孩兒想龍筋最貴氣，因此上抽了他的筋來，在此打一條龍筋絛，與父親束甲 | 第十二回 |
| F31 | 李靖's mouth falls open and he can't speak | 只嚇得張口如痴，結舌不語 | 第十二回 |
| F32 | 哪吒 says that he didn't know, a moment's mistake, begs pardon and hands the sinew back untouched | 伯父，小侄不知，一時失錯，望伯父恕罪。元筋交付明白，分毫未動 | 第十二回 |
| F33 | The sight of it wounds the Dragon King; he will go to the Jade Emperor tomorrow | 敖光見物傷情…我明日奏上玉帝 | 第十二回 |
| F34 | His father and mother weep | 李靖頓足放聲大哭…夫人亦淚如雨下 | 第十二回 |
| F35 | He kneels: one who does a thing answers for it | 哪吒見父母哭泣，立身不安，雙膝跪下…常言道：『一人做事一人當。』豈敢連累父母 | 第十二回 |
| F36 | His master sends him to heaven's gate | 吩咐哪吒：「你到寶德門……如此如此 | 第十二回 |
| F37 | The Dragon King is waiting at the shut gate; the boy knocks him down from behind and sets a foot on him | 只見南天門未開…提起手中乾坤圈，把敖光後心一圈，打了個餓虎撲食，跌倒在地。哪吒趕上去，一腳踏住後心 | 第十二回 |
| F38 | He tears off his scales, forbids him to complain, and carries him home in his sleeve as a little green snake | 抓下四、五十片鱗甲…我不許你上本，跟我往陳塘關去…只得化一個小青蛇兒。哪吒拿來放在袖裏 | 第十三回 |
| F39 | The Dragon King goes to fetch the dragon kings of all four seas; 李靖 says that this makes it worse | 我把四海龍王齊約到靈霄殿…李靖頓足曰：「此事愈反加重，如何是好 | 第十三回 |
| F40 | The dragon kings come to seize his father and mother | 四海龍君奏准玉帝，來拿你父母了 | 第十三回 |
| F41 | He weeps aloud: he did it, and his parents are made to suffer | 子作災殃，遺累父母，其心何安。」道罷，放聲大哭 | 第十三回 |
| F42 | The ring and the sash are at his master's when he faces the dragon kings | 真人收了神火罩，又收乾坤圈、混天綾，進洞 | 第十三回 |
| F43 | The four dragon kings are at the commander's house | 只見帥府前人聲擾攘…四海龍王敖光、敖順、敖明、敖吉正看間 | 第十三回 |
| F44 | He says that he did it, he will pay for it, and his parents are not to be dragged in | 『一人行事一人當』，我打死敖丙、李艮，我當償命，豈有子連累父母之理 | 第十三回 |
| F45 | He gives his body back to his parents, and dies | 還於父母，不累雙親…一命歸泉 | 第十三回 |
| F46 | The dragon kings let his parents go, and only then does he die | 四海龍王便放了李靖夫婦。哪吒便右手提劍 | 第十三回 |
| F47 | His mother buries him | 殷夫人見哪吒屍骸，用棺木盛了埋葬 | 第十三回 |
| F48 | His spirit drifts on the wind to his master | 哪吒飄飄蕩蕩，隨風而至，逕到乾元山來 | 第十三回 |
| F49 | His master: ask your mother in a dream for a temple on 翠屏山; three years of incense, and you can stand in the world again | 托一夢與你母親，離關四十里，有一翠屏山，山上有一空地，令你母親造一座哪吒行宮，你受香煙三載，又可立於人間 | 第十四回 |
| F50 | Whenever his mother closes her eyes, he stands before her | 夫人合上眼，殿下就站立面前 | 第十四回 |
| F51 | 李靖 is angry that she weeps for him | 你還哭他！他害我們不淺 | 第十四回 |
| F52 | She dares not tell her husband, and has the temple and a statue made in secret | 夫人醒來，不敢對李靖說。夫人暗著心腹人，與些銀兩，往翠屏山興工破土，起建行宮，造哪吒神像一座 | 第十四回 |
| F53 | The temple: a white wall, red doors with bronze rings, green tiles, cypresses | 行宮八字粉牆開，硃戶銅環左右排。碧瓦雕簷三尺水，數株檜柏兩重台 | 第十四回 |
| F54 | People come from near and far to burn incense, old and young together | 四方遠近居民，俱來進香…扶老攜幼 | 第十四回 |
| F55 | After half a year 李靖, marching home, passes the mountain | 半載有餘…一日回兵往翠屏山過 | 第十四回 |
| F56 | He goes in and curses the statue, which looks alive | 進得廟來，見哪吒形相如生…你生前擾害父母，死後愚弄百姓 | 第十四回 |
| F57 | He breaks it to pieces with one blow of his 鞭, and has the temple burned | 提六陳鞭，一鞭把哪吒金身打的粉碎…放火，燒了廟宇 | 第十四回 |
| F58 | The spirit comes back: no temple, red hill, burnt earth | 只見廟宇無存，山紅土赤，煙焰未滅 | 第十四回 |
| F59 | He says: I gave my bones and flesh back; why did you leave me nowhere to live? | 骨肉還於父母，你如何打我金身，燒我行官，令我無處棲身 | 第十四回 |
| F60 | He goes to his master, who says that 李靖 is in the wrong | 不若還往乾元山走一遭…這就是李靖的不是 | 第十四回 |
| F61 | Two lotus flowers and three lotus leaves; the petals laid out, the stems folded into bones, a golden pill in the middle | 把五蓮池中蓮花摘二枝，荷葉摘三個來…將花勒下瓣兒，鋪成三才，又將荷葉梗兒折成三百骨節…將一粒金丹放於居中 | 第十四回 |
| F62 | The master shouts at him to become a man | 喝聲：「哪吒不成人形，更待何時 | 第十四回 |
| F63 | Someone leaps up: face like powder, lips like cinnabar, bright eyes, one 丈 six 尺 tall; he bows to the ground before his master | 跳起一個人來，面如傅粉，唇似塗硃，眼運精光，身長一丈六尺，此乃哪吒蓮花化身，見師父拜倒在地 | 第十四回 |
| F64 | The master gives him the fire-tipped spear, the wind-and-fire wheels, and a leopard-skin bag with the ring, the sash and a gold brick | 真人傳哪吒火尖鎗…賜你腳踏風火二輪…付豹皮囊，囊中放乾坤圈、混天綾、金磚一塊 | 第十四回 |
| F65 | He shouts for 李靖 by name | 大呼曰：「李靖早來見我！…口稱老爺姓諱 | 第十四回 |
| F66 | 李靖 rides out with his halberd on a dappled horse, and sees him greatly changed | 忙提畫戟，上了青驄，出得府來…比前大不相同 | 第十四回 |
| F67 | 李靖 is beaten and flees; the wheels are fast, the horse is slow | 三五合把李靖殺的馬仰人翻…哪吒的風火輪快，李靖馬慢 | 第十四回 |
| F68 | On a hilltop stands a Taoist, leaning on a pine by a rock; 李靖 hides behind him | 只見山崗上有一道人，倚松靠石而言…李靖上崗，躲在道人之後 | 第十四回 |
| F69 | 哪吒 stabs at the Taoist; a white lotus from his mouth catches the spear | 一鎗竟刺道人。道人把口一張，一朵白蓮花接住了火尖鎗 | 第十四回 |
| F70 | The Taoist raises his sleeve; a pagoda comes down over the boy, and fire starts inside it | 袖兒望上一舉…一物往下落來，把哪吒罩在玲瓏塔裏。道人雙手在塔上一拍，塔裏火發 | 第十四回 |
| F71 | He is asked whether he owns his father, and says yes | 哪吒，你可認父親？」哪吒只得連聲答應：「老爺，我認是父親了 | 第十四回 |
| F72 | Not a bit of him is burned | 渾身上下，莫莫有燒壞些兒 | 第十四回 |
| F73 | Told to say the word, he refuses; threatened with the pagoda again, he cries it out | 還要你口稱『父親』。」哪吒不肯答應…再取金塔燒你…連忙高叫：「父親，孩兒知罪了 | 第十四回 |
| F74 | His mouth says it, his heart does not | 口內雖叫，心上實是不服 | 第十四回 |
| F75 | The Taoist gives 李靖 the pagoda, tells father and son to be at peace, and never to speak of the past again | 我秘受你這一座金塔…你父子從此和睦…再不必言其前事 | 第十四回 |
| F76 | 李靖 is the Pagoda-Bearing Heavenly King of later days | 後來父子四人，肉身成聖，托塔天王乃李靖也 | 第十四回 |
| F77 | 哪吒 goes back to his master's mountain | 哪吒見是如此，只得回乾元山去了 | 第十四回 |
| F78 | Later, father and son serve in one army | 哪吒、楊戩在左；韋護、雷震子在右；黃天化在後；金木二吒、李靖父子三人掠陣 | 第六十五回 |
| F79 | His master gives him three fire dates, and he grows eight arms and three heads | 吃了三枚火棗…長出六隻手來，共是八條臂膊；又長出三個頭來 | 第七十六回 |
| F80 | He comes to the pass like that: blue face, red hair, on the wheels; the soldiers don't know him and run to report | 哪吒現了三首八臂，登風火輪，面如藍靛，發似朱砂…走進關來。軍校不知是哪吒現此化身，著忙飛報…外面有一個三頭八臂的將官，要進關來 | 第七十六回 |
| F81 | 李靖 goes out and asks who he is; 哪吒 sees that it is him and at once calls him father | 李靖出府，果見三頭八臂的人，甚是凶惡，李靖問曰：「來者何人？」哪吒見是李靖，忙叫：「父親，孩兒是三太子哪吒 | 第七十六回 |
| F82 | After the lotus he wears a gleaming cloth over his topknot, and a 水合 robe girded with a tiger-and-dragon pattern | 頂上揪巾光燦爛，水合袍束虎龍紋 | 第三十四回 |
| F83 | After the lotus, a doorkeeper still takes him for a Taoist boy | 有一道童求見 | 第三十六回 |
| F84 | 李靖 has been in office twenty-five years | 我李靖居官二十五載 | 第十三回 |
| F85 | 李靖, back from hiding: a big man in a cloud helmet and a Taoist robe, with a halberd | 見個大漢，戴扇雲盔，穿道服，持戟而至 | 第六十四回 |
| F86 | 李靖 wears a jade belt | 你要把我這條玉帶送了纔罷 | 第十四回 |
| F87 | 太乙真人: wide sleeves, a loose robe, a silk cord, hemp shoes | 大袖寬袍，絲絛麻履，乃太乙真人來也 | 第十四回 |
| F88 | The Dragon King in court dress, his ornaments ringing; scales under his robe | 只見敖光朝服叮噹…左脅下露出鱗甲 | 第十三回 and 第十二回 |
| F89 | After this chapter, 姜子牙 leaves his mountain | 後子牙下山，正應文王羑里七載之事 | 第十四回 |
| F90 | He is seventy-two then | 弟子三十二歲上山，如今虛度七十二歲了 | 第十五回 |
| F91 | He is eighty when King Wen calls him, before the war: so the last scene is at least eight years later | 執意八十歲方被文王聘請歸國 | 第九十八回 |
| F92 | The Dragon King sends the yaksha to see what is shaking the palace | 傳與巡海夜叉李艮，看海口是何物作怪 | 第十二回 |
| F93 | The prince asks who killed the yaksha | 是甚人打死我巡海夜叉李艮 | 第十二回 |
| F95 | He tells his mother that his spirit has nowhere to rest, and hopes to be reborn in heaven | 如今我魂魄無棲…使我受些香煙，好去托生天界 | 第十四回 |
| F96 | He shouts that this time 李靖 will not be spared | 李靖休想今番饒你 | 第十四回 |
| F97 | In the fire he cries out for his life | 把哪吒燒的大叫：「饒命 | 第十四回 |
| F98 | The pagoda is given to burn him with, if he does not submit | 你便將此塔祭起燒他 | 第十四回 |
| F99 | At his master's he practises with the spear | 金霞童兒至桃園，見哪吒使鎗 | 第三十四回 |
| F100 | 李靖 has the golden pagoda with him in that army | 李靖難使金塔 | 第七十六回 |
| F101 | 李靖 is astonished; what he asks about is the magic | 李靖大驚，問曰：「你如何得此大術 | 第七十六回 |
| F102 | His mother loves him; when he comes in her dream she weeps aloud | 殷夫人終是愛子之心…夫人醒來，卻是一夢。夫人大哭 | 第十三回 and 第十四回 |
| F103 | But on the first evening she calls him the root of the family's ruin | 誰知你是滅門絕戶之禍根也 | 第十二回 |
| F104 | He mocks the prince and says that he will skin his father | 連你那老泥鰍都拿出來，把皮也剝了他的 | 第十二回 |
| F105 | An arrow he shoots in play kills 石矶's pupil | 被這一箭正中咽喉，翻身倒地而死 | 第十三回 |
| F106 | He hunts his father to kill him | 不殺你決不空回…也取你首級來 | 第十四回 |
| F107 | He bathes naked | 哪吒正赤身站立 | 第十二回 |
| F108 | He can show or hide the three heads and eight arms as he likes | 這法隱隱現現，但憑你自己心意 | 第七十六回 |
| F109 | His spirit threatens to give his mother no peace | 我便吵你個六宅不安 | 第十四回 |
| F110 | The Dragon King comes with an angry face | 李靖見敖光一臉怒色 | 第十二回 |
| F111 | He is coming back to the army from his master's, healed of a wound | 你如今養的傷痕全愈，你可先下山 | 第七十六回 |
| F112 | When 李靖 asks, 哪吒 tells him the story of the fire dates himself | 哪吒把火棗之事說了一遍 | 第七十六回 |
| F113 | He tells his father that he went to heaven's gate to stop the complaint | 請回伯父敖光不必上本 | 第十三回 |
| F114 | 李靖 goes in to report first, and 哪吒 is then called in after him | 李靖進殿回子牙，備言前事。子牙大喜，傳令：「令來。」哪吒進殿 | 第七十六回 |
| F115 | Why he burns the temple (said at home, just after): he may lose the jade belt of his office; enemies at court will accuse him | 你要把我這條玉帶送了纔罷！如今權臣當道 | 封神演義 第十四回 |
| F116 | Once he has the pagoda he turns it on enemies: 罗宣 | 李靖祭起按三十三天黃金寶塔，乃大叫曰：「羅宣！今日你難逃此難矣！」 | 封神演義 第六十五回 (his next time in the story is 第六十四回) |
| F117 | And on 孔宣, and on 高觉 (after the scene at the gate); in the chapters searched (15 to 54, 64 to 100) never on Nezha | 李靖也祭起黃金塔來，把高覺罩在裏面 | 封神演義 第九十回; 孔宣: 第七十回 |

## Characters

尺: how long it is meant to be is **not confirmed**. The novel gives its own scale: a dwarf is about four 尺 (土行孙,
第五十二回), a tall young warrior nine (第三十一回). So 哪吒 at seven, six 尺, is about two thirds of a tall man, and after
the lotus, sixteen, nearly twice one. If 李靖, a big man, is taken as nine 尺 and 1.8 m, that makes about 1.2 m and about
3 m; the sizes below follow it.

| who | age | look | clothes | who they are to the others |
|---|---|---|---|---|
| 哪吒, newborn (¶2–3) | newborn, but he runs at once (F8) | 面如傅粉 (F5): a very fair round face; silent: a tuft of black hair on the crown, bright eyes, bare feet | only 混天绫 wound round his belly like a cloth, and the gold bracelet 乾坤圈 on his **right** wrist (F6) | third son of 李靖 and 殷夫人 |
| 哪吒 at seven (¶4–18) | 七歲 (F12) | 六尺 (F12), about 1.2 m; the same fair round face (F5). silent: an ordinary build, his head at about his father's chest; black hair hanging loose to the jaw with a fringe, one small tuft on the crown tied with a hemp cord (垂髫, the hair of a small child) | silent: a child's cross-collared short jacket of undyed hemp, moss-green trousers tied at the shin, straw sandals. **In the river the book is not silent**: 脫了衣裳, 赤身站立 (F14, F107), he is naked. We keep his trousers on, a departure for a children's film. The bracelet on his right wrist; the red sash round his waist, in his hand when he washes | the same. He looks **up** at his father |
| 哪吒's spirit (¶19, 22) | seven | the boy of seven, silent: pale as moonlight paper, in whole and plain view, feet just off the ground, nothing wounded | the hemp clothes, no ring, no sash | seen by his mother in a dream |
| 哪吒 of the lotus (¶24–31) | silent: he looks a youth of about fifteen; the book calls him 道童, a Taoist boy (F83) | 面如傅粉，唇似塗硃，眼運精光 (F63): the same fair face, red lips, shining eyes; 身長一丈六尺 (F63): about 3 m, taller than his father on horseback once he stands on the wheels | 頂上揪巾光燦爛，水合袍束虎龍紋 (F82): a gleaming cloth tied over a single topknot, a loose cross-collared Taoist robe, a belt with a tiger-and-dragon pattern. silent on colour: pale lotus-leaf green with a white collar, gold cloth. The spear in one hand, a wheel under each foot, the leopard-skin bag at his hip with the ring and the sash in it (F64) | he looks **down** at his father |
| 哪吒 with three heads (¶32–36) | the youth, years later; he takes this shape by choice (F108) | 三首八臂, 面如藍靛，發似朱砂 (F80): three heads, eight arms, indigo face, cinnabar hair, the colours of the yaksha he killed at seven (F17) | silent: the same robe and cloth as before, so that he can be recognised. In the book his hands hold ring, sash, two spears and more: draw two spears, ring and sash, the other four hands open | 李靖 finds him 甚是凶惡, very fierce. silent: as he calls out, the middle face is the boy's own, eager |
| 李靖 | 居官二十五載 (F84); silent: about 48, and grey in the beard in ¶32–36 | 大漢 (F85), a big man, about 1.8 m. silent: square face, black beard to the chest | at home: silent: dark blue cross-collared robe with the 玉帶 (F86); armed: plain bronze-and-leather scale armour, a sword (F5), a halberd and the 六陈鞭 (F57, F66). At the end 戴扇雲盔，穿道服 (F85): a cloud-shaped helmet and a Taoist robe, the golden pagoda on his palm (¶33), which he lowers (¶36, ours) | husband, father, commander; the Dragon King's old friend (F25) |
| 殷夫人 | silent: about 42 | silent: gentle oval face, black hair in a low bun with a bone pin | silent: warm russet cross-collared robe with a long skirt and a wide sash; undyed white hemp when she mourns (¶19, ¶20) | 哪吒's mother; she loves him (F102). In ¶17 she has just been let go, and reaches for him in tears. She has two grown sons away from home |
| 太乙真人 | silent: ageless, looks fifty | silent: lean and upright, long black beard, a wooden pin in a high topknot | 大袖寬袍，絲絛麻履 (F87): wide-sleeved loose robe, silent on colour: grey-blue; a silk cord, hemp shoes | 哪吒's master |
| 夜叉 | silent: grown | 面如藍靛，發似硃砂，巨口獠牙 (F17) | silent: a wrap of dark green river weed and hide, bare arms; 大斧, one great axe | the Dragon King's patrol of the seas, sent to see what is wrong (F92) |
| 三太子 | silent: a young man | as a man: 持戟驍雄 in the book, fierce. As a dragon: 小龍 (F23). silent: slender jade-green dragon, eyes closed, no wound | 全裝服色 in the book, full dress. silent: jade-green scale armour | the Dragon King's third son |
| 东海龙王 | silent: old | at the house a 秀士, a scholar in human form (F26). silent: a long grey beard, wet hems. At heaven's gate and with his brothers: silent: a dragon's head with two horns and long whiskers on an old man's body, as in the Monkey King series | the house: plain sea-green scholar's robe and cloth cap. The gate: 朝服叮噹 (F88), court robe with ringing jade | an old friend of 李靖; father of the 三太子 |
| the other three dragon kings | silent: old | silent: dragon-headed like him, one red, one white, one black, so that the four are never copies | court robes in their own colours | the kings of the other seas (F43) |
| the Taoist, 燃灯道人 | silent in 第十四回, and the film gives no age. silent: old | leaning on a pine by a rock (F68); elsewhere the book calls his looks strange, 相貌稀奇，形容古怪 (第四十五回). silent: bald crown, white hair at the sides, long white eyebrows, small and calm | silent: undyed robe with very wide sleeves, hemp shoes. Not to be mistaken for 太乙真人 | he makes 哪吒 say the word, and gives 李靖 the pagoda |
| the people at the temple | old and young (F54) | every one different | village hemp in earth colours | – |
| the soldiers | silent: grown men | four, all different | plain leather and bronze scale armour, spears held upright | 李靖's side |

**Never** (the famous designs, as generally known; no film was looked at for this file): two round buns with red ribbons;
a red bellyband; a collar, skirt or cape of lotus petals; a red waistcoat and trousers with hands in the pockets; dark
rings round the eyes, gap or shark teeth; a mark or flame on the forehead; a big gold ring worn round the neck or across
the chest; flames for hair; ice-blue hair for the 三太子; 太乙真人 as a fat man on a pig or a white-beard on a crane.
Also no Ming or Qing court hats, no anime or game armour.

## Places and things

| what | how it looks |
|---|---|
| 陈塘关 | silent: a frontier town with an earth-and-timber wall and one gate, not far from the river mouth. The 帅府 (F43) is a timber hall with a paved front yard |
| the garden | 後園 with the 海棠轩 (F29), a small open pavilion among crab-apple trees. It is the fifth month: green leaves, no blossom |
| the river | 九湾河 (F15): green water, willows on both banks, boulders at the edge. When the sash is in it, all the water is red (F16): clear red light, never blood |
| 水晶宫 | silent: a palace of pale blue crystal on the sea floor, swaying |
| 肉球 | 圓轉如輪 (F4): a smooth rosy ball about as big as a melon, glowing; it opens in two clean halves like a bud, with nothing inside but light and the child |
| 乾坤圈 | 金鐲 (F6): a plain gold **bracelet** on his right wrist. The text now calls it 金圈, a gold ring: it is still the bracelet, never a hoop round the neck. silent: as big as his fist |
| 混天绫 | 紅綾, 七尺 (F6, F14): one plain red silk band, a little longer than he is tall |
| 龙筋 | silent: a long, pale, shining cord, clean, never bloody |
| 逼水兽 | the 三太子's mount (F21). silent: a scaled dark-blue beast with a horse's body and a lion's mane |
| heaven's gate (¶14; the text no longer names it) | 南天门 shut at dawn (F37). The book's gate has green glazed tiles, four pillars with red-bearded dragons, two jade bridges |
| the temple (¶20, ¶21), on 翠屏山 in the book; the text no longer names the mountain | 八字粉牆，硃戶銅環，碧瓦雕簷，檜柏 (F53): white wall, red doors with bronze rings, green tiles, a few cypresses. The book's board says 哪吒行宮; we leave the board blank, for the picture's sake |
| the statue | 形相如生 (F56): the seven-year-old, life-size, painted clay with gold. It must be clearly a statue |
| 六陈鞭 | the book gives only its name. A 鞭 of this kind is a stiff rod with joints (the book's 打神鞭 has twenty-one, 第三十八回). That it is metal is not confirmed; the caption says "battle rod". **Not a leather whip** |
| lotus | two flowers, three leaves (F61); petals laid out flat, stems folded like bones, one gold pill |
| 火尖枪 | a long spear with a flame-shaped tip (F64) |
| 风火轮 | two small wheels, one under each foot, wind and fire round the rims (F64) |
| 金塔 | 玲瓏塔, 金塔 (F70, F75): a small openwork golden pagoda that grows to cover him and is small again in 李靖's palm. In ¶33 it is on his palm; in ¶36 his hand sinks slowly, and it is still in it (he is 托塔天王 ever after, F76) |
| the city gate | the captured pass 汜水关 in the book. silent: by day |

## Lines

| ¶ | sentence | from |
|---|---|---|
| 1 | 话说陈塘关总兵李靖，夫人怀孕三年零六个月，孩子还没有生下来。 | F1, F2 |
| 1 | 李靖说："不是妖，就是怪。" | F3 |
| 2 | 当天半夜，屋里满是红光，一个肉球滴溜溜满地转。 | F4 |
| 2 | 李靖一剑劈下去，肉球分开了，跳出一个白白净净的小娃娃。 | F5 |
| 2 | 他右手的金圈叫乾坤圈，肚子上的红绫叫混天绫。 | F6, F9 |
| 3 | 李靖放下剑，把他抱了起来：明明是个好孩子。 | F8; ours: he lays the sword down |
| 3 | 神仙太乙真人收他做徒弟，取名哪吒。 | F10, F11 |
| 4 | 哪吒七岁那年夏天，要到关外去玩。 | F12, F13 |
| 4 | 母亲说："快去快回。" | F13 |
| 5 | 他坐在河边石头上，拿红绫蘸着水洗澡，河水全映红了。 | F14, F16 |
| 5 | 他不知道，这条河通着东海。 | F15 |
| 5 | 红绫摆一摆，江河晃一晃；红绫摇一摇，海底的水晶宫也跟着摇。 | F16 |
| 6 | 龙王派夜叉来看。 | F92 |
| 6 | 夜叉蓝脸红发，举着大斧，从水里钻出来大叫："你拿的什么怪东西，把宫殿都摇动了？" | F17, F18 |
| 6 | 哪吒说："你这畜生，是个什么东西，也会说话？" | F18 |
| 7 | 夜叉大怒，一斧劈来。 | F18, F19 |
| 7 | 哪吒把金圈往空中一抛，正打在他头上。 | F19 |
| 7 | 夜叉倒下去，再也没有起来。 | F19 |
| 7 | 哪吒笑着说："把我的金圈都弄脏了。" | F20 |
| 8 | 龙王的三太子骑着水兽冲出浪来："是谁打死了夜叉？" | F21, F93 |
| 8 | 哪吒说："是我。 | F22 |
| 8 | 他来骂我，打死了也没什么。" | F22 |
| 8 | 三太子挺起长戟就刺。 | F23 |
| 8 | 哪吒红绫一展，卷住了他，金圈又落了下来。 | F23 |
| 8 | 地上躺着的，是一条小龙，再也不动了。 | F23 |
| 9 | 傍晚，东海龙王气冲冲地来了。 | F25, F26, F110; ours: at dusk (the book: the same day) |
| 9 | 他是李靖的老朋友："你的儿子打死了我的三太子，还抽走了他的龙筋！" | F24, F25, F27 |
| 10 | 李靖跑到后园。 | F29 |
| 10 | 哪吒正低着头，搓一条亮闪闪的带子。 | F30; ours: his bent head, the shine |
| 10 | 他仰起脸说："父亲，龙筋最贵重，给您束铠甲。" | F30; ours: he looks up |
| 11 | 李靖张着嘴，说不出话来。 | F31 |
| 12 | 哪吒捧着龙筋去见龙王："伯父，我不知道，一时错了。 | F32 |
| 12 | 龙筋好好的，还给您。" | F32 |
| 13 | 龙王看见龙筋，伤心极了。 | F33 |
| 13 | 龙筋送回来了，三太子回不来了。 | F33; ours: the storyteller's sum of what can and can't be given back |
| 14 | 第二天，龙王上天告状。 | F33, F37 |
| 14 | 哪吒怕连累父母，不许他告，从背后把他打倒了。 | F35, F37, F38, F113 |
| 15 | 四海龙王一起来了，捉住了李靖和夫人。 | F39, F40, F43 |
| 15 | 哪吒放声大哭。 | F41 |
| 16 | 他赶到龙王面前："一人做事一人当！ | F35, F44 |
| 16 | 放了我的爹娘。 | F44 |
| 16 | 我的身子是他们给的，今天，我还给他们。" | F45; ours: a child's words for 還於父母 |
| 17 | 龙王们放了李靖和夫人。 | F46 |
| 17 | 母亲哭着喊："娘不要你还！" | F34, F102; ours: her cry (the book is silent about her at this moment) |
| 17 | 可是来不及了。 | F45, F46; ours: it answers her cry |
| 17 | 哪吒闭上眼睛，死了。 | F45; ours: he closes his eyes (the book tells the manner of it) |
| 18 | 他才七岁。 | F12; ours: the storyteller's pause |
| 19 | 夜里，母亲一闭上眼，哪吒就站在面前："我没有地方安身。 | F50, F95 |
| 19 | 请给我盖座庙。 | F49 |
| 19 | 师父说，受三年香火，我就能回来。" | F49; ours: that he tells her of the three years (in the book his master tells only him) |
| 20 | 母亲瞒着李靖，盖起了庙，供着哪吒的像。 | F52 |
| 20 | 远远近近的人都来上香。 | F54 |
| 21 | 才过了半年，李靖路过，冲进庙里骂道："你活着害父母，死了还骗人！" | F55, F56 |
| 21 | 他怕这座庙连累他丢了官，一鞭打碎了哪吒的像，又放火烧了庙。 | F57, F115; ours: the reason told as he does it (in the book he says it at home, just after) |
| 22 | 哪吒的魂儿回来，对着一片焦土说："骨肉我都还了，为什么还要烧我的家？" | F58, F59 |
| 23 | 他去找师父。 | F60 |
| 23 | 师父说："这是李靖的不对。" | F60 |
| 23 | 说着，把莲花瓣铺在地上，把荷叶梗折成骨头，大喝一声："哪吒，还不起来！" | F61, F62 |
| 24 | 莲花里跳起一个人来，个子高了一大截。 | F63 |
| 25 | 哪吒提着火尖枪，踏着风火轮，呼地冲到陈塘关："李靖！ | F64, F65 |
| 25 | 出来见我！" | F65 |
| 25 | 他不叫父亲了。 | F65; ours: pointed out for a child |
| 26 | 李靖骑在马上，也得仰起脸看他。 | F63, F64, F66; ours: the looking up, answering ¶10 |
| 26 | 李靖打不过，掉头就跑。 | F67 |
| 26 | 哪吒紧紧追赶："今天休想我饶你！" | F67, F96 |
| 27 | 山岗上，一位道人把李靖挡在身后。 | F68 |
| 27 | 他袖子一扬，一座金塔罩住了哪吒。 | F70 |
| 27 | 塔里起了火，哪吒大叫："饶命！" | F70, F97 |
| 28 | 道人问："你认不认父亲？" | F71 |
| 29 | 哪吒只好喊："父亲！" | F71, F73; ours: the two demands told as one |
| 30 | 火灭了，他一点儿也没烧坏。 | F72 |
| 30 | 可是嘴里叫了，心里还是不服。 | F74 |
| 31 | 道人把金塔给了李靖："他再不服，就拿塔罩他。" | F75, F98 |
| 31 | 哪吒踏上风火轮，走了。 | F77 |
| 32 | 很多年后，父子俩到了同一支军队里，一同打仗，却谁也不提从前。 | F75, F78, F89, F90, F91; ours: 很多年 (at least eight), and that neither speaks of the past (the Taoist tells them not to; the book never says whether they do) |
| 32 | 那座金塔，李靖只拿来打敌人，一次也没有罩过哪吒。 | F116, F117; ours: said in one sentence (the book tells each use and draws no conclusion) |
| 32 | 一天，城门外来了一个三头八臂的人，蓝脸红发，脚踏两团火。 | F80 |
| 32 | 士兵们不认得他，慌忙跑去报信。 | F80 |
| 33 | 李靖托着金塔走出去，仰起脸问："来的是什么人？" | F81, F100; ours: the pagoda in his hand, and that he looks up |
| 34 | 那人一见是他，连忙叫道："父亲！ | F81 |
| 34 | 是我，哪吒！ | F81 |
| 34 | 吃了师父三颗枣，就长成这样了！" | F79, F112; ours: that he says it unasked, in a child's words (in the book 李靖 asks first) |
| 35 | 这一回，没有人逼他。 | F81, F71; ours: the storyteller points it out |
| 36 | 李靖愣住了，慢慢放下了手里的金塔。 | F101, F100; ours: that he lowers the pagoda |
| 37 | 那一年，一个在前面逃，一个在后面追。 | F67, F96; ours: the storyteller looks back at ¶26 |
| 37 | 这一天，父子俩还是一前一后，走进了城门。 | F114; ours: that they walk in through the gate one behind the other (the book: 李靖 goes in first, and 哪吒 is called in after him) |

## Ours

23 of the 86 sentences have something of ours; the other 63 rest wholly on the book. No event of the book is
changed or moved. What we add is mostly at the death and in the last scene: a cry and a gesture. On 2026-12-30 a fresh reader held every addition to the owner's test (a natural extension of the book, never stitched on):
the thought at the end, 不是妖，也不是怪，明明是个好孩子, went (nothing he has just seen leads to it), and 哪吒's reason for stopping the Dragon
King, 怕连累父母, came back from the book (¶14, F35). For
the owner to approve or strike out, the largest first:

1. **李靖 lowers the pagoda** (¶33, ¶36). The book has him in that army with the pagoda (F100) and has him go out, ask, and be
   astonished (F81, F101). That he carries it out to the gate, and that his hand sinks when he hears 父亲, is ours. It makes him
   gentler than the book does: there he only asks 你如何得此大術, how did you come by this great magic, and goes in to report. It is the
   answer to ¶31, where he is given the pagoda to punish his son with.
   **The two walk in through the gate, one behind the other** (¶37, added 2026-12-30: the pagoda alone felt like stopping a second
   too soon). In the book 李靖 goes in to report and 哪吒 is then called in after him (F114). Told against the chase of ¶26.
2. **娘不要你还！ 可是来不及了** (¶17). The book has her weep on the first evening (F34) and after his death (F102), and is
   silent about her at the moment itself. The cry is ours, so that somebody who loves him refuses what he gives.
3. **这一回，没有人逼他** (¶35). In the book 李靖 asks only who is there, and 哪吒 says "father" at once (F81). That it matters is
   ours; the book makes nothing of the word. It is fair because the film no longer hides what speaks against it: ¶31
   says what the pagoda is for, and in ¶33 it is in his father's hand.
4. **李靖 never once turns the pagoda on him again** (¶32). The book gives it to him to burn 哪吒 with if he disobeys, and after
   that shows it thrown only at enemies: 罗宣 (F116), 孔宣 and 高觉 (F117). Chapters 15 to 54 and 64 to 100 were searched;
   55 to 63 could not be had, and 李靖 is not yet back in the story there. The book draws no conclusion; the sentence is ours.
   And **却谁也不提从前** (¶32). The Taoist orders it: 再不必言其前事 (F75). That they keep to it, on both sides, is ours; the book
   never shows them speaking of it.
5. **龙筋送回来了，三太子回不来了** (¶13): the storyteller's sum, the hinge of the film. The Dragon King's grief before it is the
   book's (F33).
6. **Looking up**: he at his father (¶10), his father at him (¶26, ¶33). The heights are the book's (F12, F63).
7. **吃了师父三颗枣，就长成这样了！** (¶34). In the book too he tells his father of the dates (F112), but only when
   he is asked, after 李靖 is astonished; here he blurts it out first. The child's words are ours.
8. **他才七岁** (¶18), **他不叫父亲了** (¶25): the storyteller points at what the book shows.
9. **师父说** (¶19): in the book his master tells only him of the three years. **哪吒不许他告** (¶14): he says so in the book, but
   after the blow (F38).
10. Small ones: 李靖 lays the sword down; dusk; the bent head and the shine of the cord; a child's words for 還於父母; he
    closes his eyes; the two demands in the pagoda told as one; 很多年 (at least eight, F89 to F91).
11. The looks marked "silent" in the tables, and his trousers in the river, which are against the book.

Gone since the first version: he lays down the ring and the sash himself; 他自己站住了; 是他的孩子; the tears in the Dragon King's
eyes. Gone since the second: 没有人问他认不认父亲; 学本领去了.

## Left out

Where a cut makes a person better or worse than the book does, it is said in bold.

**At the river and at home**

- The dream before the birth; 灵珠子 (F7), the hour of his birth and the 1,700 deaths foretold; his destined place as
  姜子牙's vanguard. Without it nothing excuses or explains him: he is only a child. His claim to be 灵珠子 before the dragon
  kings goes with it.
- The servant who goes with him to the river; his two elder brothers, 金吒 and 木吒.
- Half of his talk with the 三太子: he laughs at him and says that he will skin his father (F104). His foot on the prince's
  neck. **Kinder than the book.** What stays is 是我。他来骂我，打死了也没什么.
- 李靖 not believing it at first (F28).
- His mother calling him the root of the family's ruin (F103). **She is kinder than in the book**, and more so with the
  cry in ¶17.

**Heaven's gate**

- Told in one sentence, 哪吒怕连累父母，不许他告，从背后把他打倒了. Not told: that his master sent him there (F36) with a charm that hid him; the foot
  on the Dragon King's back; ten or twenty blows; forty or fifty scales torn off, with blood; the little green snake in
  his sleeve (F37, F38). **Kinder than the book by far.** But without his master's order the blow is also his alone.
- That the four kings come with the Jade Emperor's leave (F40).

**石矶, a third death**

- The whole episode: he tries the great bow in the gate tower, and the arrow kills 石矶's pupil (F105); he strikes down a second
  pupil; his master burns her in his stead. **Kinder than the book: there he has killed three, here two.** It is also why he
  has neither ring nor sash when he faces the kings: his master is keeping them (F42). The film does not say so.

**The death and the temple**

- His master's whispered advice on how to save his parents (第十三回, 附耳曰). In the film the choice is his alone: a trusted
  grown-up must not seem to recommend it to a child.
- His burial by his mother (F47); the dream now follows the death. That the temple stands on 翠屏山 (F49).
- The manner of his death. The Dragon King's praise 也有孝名: the film never praises what he does.
- 李靖 scolding his wife for weeping (F51). His fear for his office is back since 2026-12-30 (¶21, F115), told as he burns the
  temple, where the book has him say it at home just after. That his spirit drifts to his master, who
  sends him to ask for the temple (F48, F49). The spirit's threat to give his mother no peace (F109). **Kinder than the
  book.**
- 李靖 forbidding the pilgrims to come; his master telling 李靖 that he was narrow-hearted.

**The hunt and the pagoda**

- **That he means to kill his father**: 不殺你決不空回, 也取你首級來 (F106). The film has the first half of the same shout, 今天休想我饶你
  (F96). **Kinder than the book**: a listener hears anger, not a killing.
- 木吒's fight, 李靖's despair, 文殊 and the post that catches 哪吒, the beating. Not needed, and 李靖's despair must not come back
  in the storyboard.
- On the ridge: the Taoist making father and son fight; 哪吒's thrust at the Taoist and the white lotus that catches the
  spear (F69). **Without the thrust the Taoist seems harsher and 哪吒 kinder**: in the book the pagoda answers an attack. 哪吒
  forced to kneel.
- That the pagoda is given to **burn** him with (F98); the film says 拿塔罩他, after the fire has been shown.
- That he goes back to his master's mountain and practises there with the spear (F77, F99); the film says only 走了. That he
  bows to his master when he leaps out of the lotus (F63).
- 燃灯道人's name; that 太乙真人 had asked him there. 李靖's later title, 托塔天王 (F76).

**The last scene**

- Why he comes from outside: he has been away, wounded, and is healed (F111).
- That he can show or hide the three heads as he likes, and comes to the gate like that by choice (F108). 就长成这样了 sounds as
  if he could not help it: **a little more of a child than in the book**, where he is frightened only at first.
- 姜子牙, who sends 李靖 out; that what astonishes 李靖 is the magic, and that he asks about it (F101); the report, and everyone's
  congratulations.

## Not what people remember

- **He is not defending anyone.** No dragon eats children, sends drought or drowns the town. It begins with a bath, on a
  hot day. The Dragon King is a rain god and 李靖's old friend, and it is his palace that is shaken first.
- **There is no flood at 陈塘关**, and no crowd of townspeople.
- **The yaksha and the prince strike first, but 哪吒 insults first**: 你那畜生 (F18). He laughs at the one death and shrugs at the
  other (F20, F22).
- **The sinew was a present**: a belt cord for his father's armour.
- **He says he is sorry by saying that he didn't know** (F32). The prince had told him his name.
- **He strikes the Dragon King from behind** to stop him from complaining, and that brings the four kings.
- **He gives his life to get his parents back**, not as a reproach to his father. They are let go first (F46). The anger
  comes later, when his father burns the temple.
- **His father smashes the statue and burns the temple**, and 哪吒 hunts him with a spear. His master says that 李靖 is in
  the wrong.
- **It ends in a forced peace**: the pagoda, the word "father", and a heart that is not convinced (F74). The book shows no
  other reconciliation; its later scene (F81) is a few lines long and passes at once to the magic.
- **The 乾坤圈 is a bracelet**, on his right wrist. After the lotus he wears a Taoist robe, not lotus petals.
- **The spear and the wheels come only after the lotus.** Three heads and eight arms come much later, with a blue face
  and red hair.
- The dragon kings are 敖光, 敖顺, 敖明, 敖吉 here, not 敖广 and the rest. No demon pill, no friendship with 敖丙, no pig.

## For the owner

1. **The last picture, and it is ours**: 李靖 lowers the pagoda (¶36). The scene is the novel's
   (第七十六回); there 哪吒 says "father" at once, and 李靖 is only astonished at the magic. The lowered hand answers ¶31 without a word, and it makes him
   gentler than the book does. To strike the gesture: "李靖走出去，仰起脸问" in ¶33 and "李靖愣住了。"
   in ¶36. ¶37, the two walking in one behind the other, is ours too, from the order in which the book has them go in. The film could also stop earlier: at the lotus (¶24), bright, but it hides that he then hunts his father; or at the
   pagoda (¶31), honest and cold, a word he was made to say. I would keep the ending as it is.
2. **娘不要你还！** (¶17), also ours. A child who hears "today I give it back to them" hears at once that his mother does not
   want it. To strike it: "龙王们放了李靖和夫人。哪吒闭上眼睛，死了。"
3. **How gentle the film makes him** (Left out, in bold). The two that weigh most:
   - He means to **kill** his father. The film says 今天休想我饶你; the book goes on: 不杀你，我决不回去.
   - Heaven's gate is one sentence. The torn scales and the little green snake in his sleeve are true to the book, funny and
     cruel, and cost about 12 s.
4. **The hardest scene** (¶16 to ¶18). Suggested pictures: the boy, small, before the four kings; the mother reaching;
   then only the evening river. No blade, no wound, no body. Not a sword in the rain, which is how the 1979 film is
   remembered. The book has his ring and sash at his master's then, and the film doesn't mention them: draw him without
   them, and don't show him laying them down.
5. **The Monkey King series** (《西游记》 第四回) has a different 哪吒: a small boy with milk teeth, in armour, three heads and **six**
   arms, and a wheel of fire held as a weapon; here he is tall, in a robe, on two wheels, with a spear, and has
   **eight** arms. 李靖 is a heavenly king in armour there. The Dragon King of the East is 敖广 there and 敖光 here (this film
   only says 东海龙王). 《西游记》 第八十三回 even tells this story another way: he is three days old, and the Buddha
   makes him the lotus body and gives the pagoda. Two books: I would give the two boys different designs and say so in
   the description. The Dragon King can share one design.
6. **Sheets**: he needs four (newborn, seven, lotus youth, three heads), and 李靖 two (black beard, grey beard).
7. **Length**: about 479 s read aloud, 6.9 minutes, just at the 60 beats a storyboard may have. See Working notes.

## Working notes

**Spirit**: a boy with more strength than sense finds that some things can't be given back, and gives back all he has;
and long after, with nobody making him, he calls his father "father", and his father puts the pagoda down. The feeling to leave: an ache for a seven-year-old, then the quiet of being
recognised.

**Ending**: the novel's last scene between the two, the pagoda lowered, and father and son going in through the gate, one behind the
other: the shape of the chase, with everything in it changed. No embrace. A fresh reader chose it blind over stopping at the pagoda.

**Register**: the storyteller of a 神魔小说, 话说: quick and funny at the river, plain and slow in the middle, short
sentences where it hurts, no comment.

| Planted | Paid |
|---|---|
| ¶1 不是妖，就是怪 | ¶3 明明是个好孩子 |
| ¶6 蓝脸红发, the yaksha | ¶32 蓝脸红发, himself |
| ¶10 he looks up, with a present | ¶26 and ¶33 his father looks up |
| ¶10 父亲, freely | ¶25 no longer; ¶29 forced; ¶34 freely |
| ¶12 还给您, the sinew | ¶16 还给他们; ¶17 娘不要你还; ¶22 骨肉我都还了 |
| ¶26 今天休想我饶你 | ¶27 饶命 |
| ¶26 he flees in front, his son chases behind | ¶37 一前一后，走进了城门 |
| ¶28 你认不认父亲, ¶29 哪吒只好喊 | ¶35 没有人逼他 |
| ¶31 the pagoda, to hold him down | ¶33 in his father's hand; ¶36 lowered |
| ¶7, ¶8 再也没有起来, 再也不动了 | ¶17 死了 |

**Length**: 1,482 characters, about 479 s by `storylen.py` (60 beats), over the 430 s allowed. If it must be shorter, take
¶20's second sentence, ¶30's first, or ¶35 whole (the second reader's suggestion).

**For the storyboard**: the river turns red because of the sash, and must look like silk and light, not blood. The
three deaths happen in one plain gesture or between pictures. The spirit is whole and calm. The fire in the pagoda is
short, and he comes out untouched. In the last scene no embrace and no tears: the lowered hand is enough,
and the pagoda stays in it.

**By ear**: 哪吒 Nézhā (not nǎ, not nà); 乾坤圈 qiánkūn quān; 混天绫 hùntiān líng; 夜叉 yèchā; 长戟 chángjǐ, but 长成 zhǎngchéng; 一人做事一人当 dāng; 供着 gòng;
还 huán in 还给您, 还给他们, 不要你还, 都还了, but hái in 还没有, 还抽走了, 还骗人, 哪吒，还不起来, 还是, 为什么还要; 焦土
jiāotǔ; 荷叶梗 gěng.

**Not checked**: chapters 15 to 100 were searched, not read (the fact-checker's own search lacked 第四十, 四十一, 四十三, 五十一,
六十二, 七十四 and 七十九回); the length of an old 尺; the look of the film versions to avoid, and how the 1979 film stages his
death, are from general knowledge; nothing was read aloud by a voice, only by eye.
