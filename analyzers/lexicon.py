"""Leksikon heuristik (ID + EN). Daftar ini adalah penanda gaya, BUKAN bukti AI."""
TRANSITIONS = {
 "id": ["selain itu","oleh karena itu","dengan demikian","di sisi lain","namun","akan tetapi","lebih lanjut",
        "selanjutnya","secara keseluruhan","pada akhirnya","dalam hal ini","sebagai contoh","misalnya",
        "dengan kata lain","oleh sebab itu","sementara itu","di samping itu","tidak hanya itu","pertama",
        "kedua","ketiga","terakhir","kesimpulannya","singkatnya","hal ini","adapun","bahkan","sehingga"],
 "en": ["furthermore","moreover","additionally","however","therefore","thus","in addition","consequently",
        "on the other hand","in conclusion","overall","ultimately","for example","for instance","firstly",
        "secondly","finally","in summary","notably","importantly","as a result","nevertheless"],
}
# Frasa yang sering muncul berlebihan dalam keluaran LLM (berbasis observasi umum, tidak tervalidasi)
AI_STYLE_PHRASES = {
 "id": ["memainkan peran penting","peran yang sangat penting","sangat penting untuk","tidak dapat dipungkiri",
        "di era digital","era modern ini","dalam konteks ini","secara signifikan","berbagai aspek",
        "secara komprehensif","komprehensif","holistik","signifikan","optimal","krusial","esensial",
        "memberikan dampak","dampak yang signifikan","berkontribusi","menjadi kunci","lanskap",
        "perlu dicatat bahwa","penting untuk dicatat","dengan demikian dapat disimpulkan","secara keseluruhan",
        "tidak hanya","tetapi juga","merupakan salah satu","seiring dengan perkembangan","menghadirkan",
        "mendalam","menavigasi","memastikan bahwa","pada akhirnya","inovatif","transformatif"],
 "en": ["plays a crucial role","it is important to note","in today's","delve","delves","tapestry","landscape",
        "multifaceted","comprehensive","holistic","pivotal","crucial","seamless","robust","leverage",
        "foster","underscore","navigate","realm","in conclusion","furthermore","moreover","notably",
        "a testament to","ever-evolving","not only","but also"],
}
GENERIC_PHRASES = {
 "id": ["berbagai hal","banyak faktor","sangat penting","sangat berpengaruh","banyak manfaat","berbagai manfaat",
        "dapat disimpulkan bahwa","secara umum","pada umumnya","dalam berbagai bidang","berbagai pihak",
        "aspek kehidupan","masyarakat luas","semakin berkembang","tidak dapat dipisahkan"],
 "en": ["various aspects","many factors","in many ways","a wide range of","plays an important role",
        "in general","various fields","society as a whole"],
}
CAUSAL = {"id": ["karena","sebab","akibat","sehingga","menyebabkan","disebabkan","mengakibatkan","oleh karena","berdampak","maka"],
          "en": ["because","therefore","due to","causes","caused","leads to","results in","as a result","hence"]}
HEDGES = {"id": ["mungkin","kemungkinan","diduga","cenderung","tampaknya","relatif","sekitar"],
          "en": ["may","might","possibly","likely","suggests","appears","approximately"]}
FIRST_PERSON = {"id": ["saya","kami","penulis","aku","kita"], "en": ["i","we","my","our"]}
CLOSING_OPENERS = {"id": ["secara keseluruhan","kesimpulannya","dengan demikian","oleh karena itu","singkatnya","pada akhirnya"],
                   "en": ["in conclusion","overall","in summary","ultimately","to sum up"]}
STOPWORDS_ID = set("""yang dan di ke dari untuk dengan pada dalam ini itu adalah sebagai atau juga oleh tidak akan
dapat karena bahwa lebih telah sudah ada para serta agar maka bagi secara hal tersebut merupakan antara namun
jika saat masih yaitu yakni oleh setiap sangat kami saya kita mereka ia dia nya pun bisa harus lain banyak
""".split())
STOPWORDS_EN = set("""the a an and or of to in on for with by is are was were be been this that these those it its as at
from which who whom not but also can may will would should their there they we our you your i he she""".split())

def lang_key(lang: str) -> str:
    return "en" if lang == "en" else "id"
