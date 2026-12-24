const SERVANT_ALIASES = {
  1: ["盾娘", "学妹", "玛修", "马修"],
  2: ["呆毛", "呆毛王", "吾王", "亚瑟王", "骑士王", "蓝呆", "saber", "阿尔托利亚"],
  3: ["黑呆", "黑saber", "黑王", "黑无毛"],
  4: ["莉莉", "lily", "白saber", "呆毛lily"],
  5: ["尼禄", "红saber", "暴君", "罗马之花"],
  6: ["飞哥", "齐格飞"],
  8: ["阿提拉", "阿蒂拉", "匈奴王"],
  11: ["红a", "红茶", "阿茶", "卫宫"],
  12: ["闪闪", "金闪闪", "英雄王", "金皮卡"],
  13: ["绿茶", "罗宾"],
  14: ["阿塔", "猫茶"],
  16: ["阿拉什", "流星一条"],
  17: ["大狗", "狗哥", "汪酱", "库丘林", "狗子"],
  18: ["伊丽莎白", "龙娘", "粉毛"],
  20: ["p狗", "旧狗"],
  23: ["船长", "黑胡子", "蒂奇"],
  27: ["牛若", "遮那王"],
  31: ["c妈", "美狄亚"],
  37: ["孔明", "诸葛", "二世", "韦伯", "王妃", "村夫"],
  38: ["c狗", "术狗"],
  39: ["小次郎", "门卫"],
  47: ["b叔", "海格力斯", "赫拉克勒斯"],
  51: ["金时", "坂田金时"],
  58: ["猫", "玉藻猫"],
  59: ["贞德", "尺子"],
  62: ["玉藻", "玉藻前", "c玉"],
  65: ["德雷克", "船长"],
  68: ["冲田", "总司"],
  69: ["信长", "魔王"],
  70: ["师匠", "斯卡哈"],
  73: ["圣诞黑呆", "骑黑呆"],
  76: ["小莫", "莫德雷德", "叛逆骑士"],
  78: ["黑枪呆", "枪黑呆"],
  84: ["阿周那", "白弓"],
  85: ["迦尔纳", "施舍"],
  86: ["x毛", "谜之女主角x"],
  90: ["花嫁", "花嫁尼禄", "新娘尼禄"],
  94: ["阿福", "astolfo"],
  95: ["幼闪", "小闪闪"],
  96: ["岩窟王", "基督山"],
  98: ["狂狗", "黑狗"],
  99: ["梅芙", "女王梅芙"],
  106: ["黑贞", "贞德alter", "龙之魔女"],
  108: ["大帝", "征服王", "伊斯坎达尔"],
  112: ["酒吞"],
  114: ["赖光", "妈妈"],
  118: ["拉二", "奥兹", "奥斯曼狄斯"],
  119: ["白枪呆", "枪呆"],
  121: ["湖之骑士"],
  123: ["高文", "太阳骑士"],
  127: ["达芬奇", "小达芬奇"],
  128: ["枪玉藻", "玉藻枪"],
  129: ["弓呆", "泳装呆毛"],
  136: ["伊莉雅", "小学生"],
  137: ["小黑", "克洛伊"],
  142: ["弓凛", "伊什塔尔", "凛"],
  143: ["小恩", "恩奇都"],
  144: ["大姐姐", "魁札尔"],
  145: ["c闪", "贤王", "术闪"],
  150: ["梅林", "花之魔术师"],
  153: ["武藏", "宫本武藏"],
  154: ["王哈", "山中老人"],
  157: ["黑a", "卫宫alter"],
  160: ["旧剑", "亚瑟", "男亚瑟"],
  166: ["bb", "bb酱"],
  173: ["福尔摩斯", "侦探"],
  179: ["骑黑呆", "黑呆骑"],
  182: ["骑凛"],
  195: ["阿比", "阿比盖尔"],
  196: ["艾蕾", "冥界女神"],
  215: ["斯卡蒂", "c妈斯卡蒂"],
  219: ["狂贞", "黑贞狂"],
  247: ["黑弓", "阿周那alter"],
  265: ["尺呆"],
  272: ["超人", "超人俄里翁"],
  284: ["卡斯特", "术呆", "阿尔托莉雅卡斯特"],
  297: ["道满", "和尚"],
  302: ["村正"],
  309: ["摩根", "雨之魔女"],
  312: ["美露莘", "梅柳齐娜"],
  314: ["光炮", "高扬斯卡娅"],
  315: ["哈贝", "哈贝喵"],
  316: ["奥伯龙", "虫"],
  351: ["archetype", "爱尔奎特"],
  369: ["言峰", "麻婆"],
  371: ["烟镜", "特斯卡"],
  373: ["库库", "库库尔坎"],
  386: ["狂卡斯特"],
  413: ["青子", "苍崎青子"],
  414: ["草十郎"],
  415: ["有珠", "久远寺有珠"],
  444: ["所长", "奥尔加玛丽", "u奥尔加玛丽"],
  459: ["所罗门", "魔术王"],
};

const SERVANT_NAME_RULES = [
  { includes: ["阿尔托莉雅·潘德拉贡"], excludes: ["Alter", "Lily", "卡斯特", "圣诞"], classLabel: "剑阶", aliases: ["呆毛", "呆毛王", "吾王", "蓝呆"] },
  { includes: ["阿尔托莉雅·潘德拉贡〔Alter〕"], classLabel: "剑阶", aliases: ["黑呆", "黑王"] },
  { includes: ["阿尔托莉雅·潘德拉贡〔Lily〕"], aliases: ["莉莉", "白saber"] },
  { includes: ["阿尔托莉雅·潘德拉贡"], classLabel: "枪阶", excludes: ["Alter"], aliases: ["枪呆", "白枪呆"] },
  { includes: ["阿尔托莉雅·潘德拉贡〔Alter〕"], classLabel: "枪阶", aliases: ["黑枪呆"] },
  { includes: ["阿尔托莉雅·潘德拉贡"], classLabel: "弓阶", aliases: ["弓呆"] },
  { includes: ["阿尔托莉雅·潘德拉贡"], classLabel: "尺阶", aliases: ["尺呆"] },
  { includes: ["阿尔托莉雅·卡斯特"], classLabel: "术阶", aliases: ["卡斯特", "术呆"] },
  { includes: ["吉尔伽美什"], classLabel: "弓阶", aliases: ["闪闪", "金闪闪"] },
  { includes: ["吉尔伽美什"], classLabel: "术阶", aliases: ["贤王", "c闪"] },
  { includes: ["诸葛孔明"], aliases: ["孔明", "二世"] },
  { includes: ["玛修"], aliases: ["盾娘", "学妹"] },
  { includes: ["库·丘林"], classLabel: "枪阶", excludes: ["Prototype", "Alter"], aliases: ["大狗", "狗哥"] },
  { includes: ["库·丘林〔Alter〕"], aliases: ["狂狗", "黑狗"] },
  { includes: ["卫宫"], classLabel: "弓阶", excludes: ["Alter"], aliases: ["红a", "红茶"] },
  { includes: ["贞德〔Alter〕"], classLabel: "仇阶", aliases: ["黑贞"] },
  { includes: ["莫德雷德"], classLabel: "剑阶", aliases: ["小莫"] },
  { includes: ["斯卡哈"], classLabel: "枪阶", aliases: ["师匠"] },
  { includes: ["斯卡哈·斯卡蒂"], aliases: ["斯卡蒂"] },
  { includes: ["伊什塔尔"], classLabel: "弓阶", aliases: ["弓凛", "凛"] },
  { includes: ["玉藻前"], classLabel: "术阶", aliases: ["玉藻", "c玉"] },
  { includes: ["梅林"], aliases: ["梅林"] },
  { includes: ["摩根"], aliases: ["摩根"] },
  { includes: ["奥伯龙"], aliases: ["奥伯龙", "虫"] },
  { includes: ["苍崎青子"], aliases: ["青子"] },
  { includes: ["奥尔加玛丽"], aliases: ["所长"] },
  { includes: ["所罗门"], aliases: ["所罗门"] },
];

const CE_ALIASES = {
  34: ["万华镜", "万华"],
  80: ["蒙娜丽莎", "蒙娜", "丽莎"],
  330: ["午餐", "午饭", "午餐时光"],
  910: ["午茶", "下午茶", "午茶时光"],
  1080: ["芙尔摩斯", "福尔摩斯"],
  1121: ["晚餐", "晚饭"],
  2020: ["之晨", "早餐", "早晨", "早饭"],
  2142: ["秘密任务", "骑兵礼装"],
  2209: ["一针", "小针", "护士针"],
  2233: ["花嫁礼装", "新娘"],
  2437: ["异星之神", "神礼装"],
  2509: ["迦勒底之人", "所长礼装"],
};

const CE_NAME_RULES = [
  { includes: ["午茶时光"], aliases: ["午茶", "下午茶"] },
  { includes: ["午餐时光"], aliases: ["午餐", "午饭"] },
  { includes: ["晚餐时光"], aliases: ["晚餐", "晚饭"] },
  { includes: ["迦勒底之晨"], aliases: ["之晨", "早餐"] },
  { includes: ["蒙娜丽莎"], aliases: ["蒙娜", "丽莎"] },
  { includes: ["万华镜"], aliases: ["万华"] },
];

function normalizeSearch(text) {
  return String(text || "").toLowerCase().replace(/\s+/g, "");
}

function aliasesFromRules(item, rules) {
  const name = item.name || "";
  const aliases = [];
  (rules || []).forEach((rule) => {
    if (rule.classLabel && rule.classLabel !== item.classLabel) return;
    if (rule.includes && !rule.includes.every((part) => name.includes(part))) return;
    if (rule.excludes && rule.excludes.some((part) => name.includes(part))) return;
    aliases.push(...(rule.aliases || []));
  });
  return aliases;
}

window.SERVANT_ALIASES = SERVANT_ALIASES;
window.SERVANT_NAME_RULES = SERVANT_NAME_RULES;
window.CE_ALIASES = CE_ALIASES;
window.CE_NAME_RULES = CE_NAME_RULES;
window.normalizeSearch = normalizeSearch;
window.aliasesFromRules = aliasesFromRules;
