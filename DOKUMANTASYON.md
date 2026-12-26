# Elektrikli araç şarj istasyonu yerleştirme

Bu proje, bir şehirde **K yeni şarj istasyonunun** nereye kurulması gerektiğini hesaplar. İlk uygulama
bölgesi İzmit merkezdir. Aday yerler gerçek otoparklardır. Yoğun yollara, nüfusa, trafolara ve mevcut
istasyonlara bakılır, bunların hangisinin ne kadar önemli olduğuna kullanıcı karar verir.

**İçindekiler**

1. [Problem](#1-problem)
2. [Genel bakış ve çalıştırma](#2-genel-bakış-ve-çalıştırma)
3. [Veri](#3-veri)
4. [Model](#4-model)
5. [Teori](#5-teori)
6. [Algoritma ve kod](#6-algoritma-ve-kod)
7. [Doğrulama](#7-doğrulama)
8. [Sonuçlar](#8-sonuçlar)
9. [Duyarlılık analizi](#9-duyarlılık-analizi)
10. [Varsayımlar ve sınırlar](#10-varsayımlar-ve-sınırlar)
11. [Sözlük](#11-sözlük)
12. [Kaynaklar](#12-kaynaklar)

---

## 1. Problem

**Verilen:** bir yol ağı, aday otoparklar, etkenlerin yüzdeleri ve bir K sayısı.
**İstenen:** puanı en yüksek olan K otoparklık küme.

Tek tek otoparklara değil **kümelere** puan veriyoruz. Çünkü en iyi 10 otoparkı ayrı ayrı seçersek hepsi
aynı kalabalık mahalleye düşebilir ve aynı insanlara hizmet eder. Bir istasyonun değeri, diğerlerinin nerede
olduğuna da bağlıdır.

Bütün kümeleri denemek mümkün değildir. İzmit'te 500 aday arasından 10 istasyon seçmenin

$$\binom{500}{10} \approx 2{,}5 \times 10^{20}$$

yolu vardır. Saniyede bin kümeye puan versek yaklaşık 8 milyar yıl sürerdi. Bu yüzden K = 1 için bütün
adayları deniyor, K > 1 için **simulated annealing** kullanıyoruz.

---

## 2. Genel bakış ve çalıştırma

```
 OpenStreetMap, EPDK, WorldPop
            │
            ▼
      veri_cek.py ──────►  veri/*.csv              ham veri
            │
            ▼
      hazirla.py  ──────►  algorithm/*.in          graf + etkenler + adaylar
            │              algorithm/*_adaylar.csv node id → koordinat
            ▼
      algorithm/ (C++) ─►  puan + seçilen node'lar
            │
            ├──► haritala.py    ──►  harita.html       sonucu haritada gösterir
            └──► duyarlilik.py  ──►  duyarlilik.csv    sonuç ne kadar güvenilir?
```

| Dosya | Görevi |
|---|---|
| `veri_cek.py` | Ham veriyi internetten çeker, CSV olarak yazar |
| `hazirla.py` | Grafı temizler, etkenleri node'lara dağıtır, C++ girdisini yazar |
| `algorithm/input.hpp` | Girdiyi okur (`Factor`, `Input`) |
| `algorithm/preprocess.hpp` | Bir kez yapılan hesaplar: bütün mesafeler ve istasyon puanları |
| `algorithm/algorithm.hpp` | Puan fonksiyonu, K = 1 çözümü, simulated annealing |
| `algorithm/test.cpp` | Çalıştırılan program. Girdiyi okur, puanı ve seçilen node'ları yazar |
| `algorithm/test.in` | Elle kontrol edilebilen küçük bir girdi |
| `haritala.py` | Seçilen istasyonları gerçek harita üzerinde gösterir |
| `duyarlilik.py` | Tahminleri oynatıp seçimin değişip değişmediğini ölçer |
| `veri/` | Ham veriler ve indirme önbelleği |

`algorithm/main.cpp` projenin ilk denemesinden kalmadır, kullanılmaz.

### Çalıştırma

```bash
source venv/bin/activate

# 1. Girdiyi hazırla (yüzdeler verilmezse script sorar)
python hazirla.py --trafik 20 --nufus 0 --trafo 5 --ceza 15 --kapsama 60 --k 10 \
                  --cikti algorithm/izmit_k10.in

# 2. Derle ve çöz (yaklaşık 45 saniye)
g++ -std=c++23 -O2 algorithm/test.cpp -o algorithm/test
./algorithm/test < algorithm/izmit_k10.in

# 3. Çıkan node'ları haritada göster
python haritala.py 1821 6910 16820 31937 32684 38180 43859 49098 60352 66448

# 4. Seçimin güvenilirliğini ölç (yaklaşık 20-25 dakika, internet kullanmaz)
python duyarlilik.py --trafik 20 --nufus 0 --trafo 5 --ceza 15 --kapsama 60 --k 10
```

`veri_cek.py`'yi yeniden çalıştırmaya gerek yoktur, veriler repodadır. Sıfırdan çalıştırılırsa 100 MB
civarında indirme yapar.

---

## 3. Veri

| Dosya | İçerik | Miktar | Kaynak |
|---|---|---|---|
| `nodes.csv` | Yolların kavşak ve kıvrım noktaları | 68.257 | OpenStreetMap |
| `edges.csv` | Yönlü yol parçaları, uzunluk ve sınıf | 130.687 | OpenStreetMap |
| `otopark.csv` | Aday yerler | 516 | OpenStreetMap |
| `trafo.csv` | Trafolar | 25 | OpenStreetMap |
| `istasyon.csv` | Mevcut, halka açık şarj istasyonları | 110 (330 soket) | EPDK |
| `nufus.csv` | Yaklaşık 100 m'lik piksellerde nüfus | 18.402 piksel, 488.519 kişi | WorldPop |

Veriler 24 Aralık 2026'da çekildi. Yol, nüfus, istasyon ve trafo için merkezin çevresindeki 14 × 14 km'lik
kare, adaylar için 10 × 10 km'lik kare kullanıldı. Aradaki pay, kenardaki adayların çevresinin de
bilinmesi içindir.

**Mevcut istasyonlar neden OpenStreetMap'ten alınmıyor?** Orada aynı bölge için yalnızca 10 kayıt vardı.
EPDK'nın lisanslı istasyon listesinde halka açık 124 kayıt çıktı. Birbirine 50 m'den yakın olanlar
birleştirilince 110 istasyon kaldı, soket sayıları toplandı.

**Trafik ölçüm değildir.** Açık bir trafik verisi bulamadığımız için yolun sınıfından tahmin edilir:

| Sınıf | Yoğunluk | Sınıf | Yoğunluk | Sınıf | Yoğunluk |
|---|---|---|---|---|---|
| motorway | 100 | secondary | 35 | residential | 5 |
| trunk | 80 | tertiary | 20 | living_street | 3 |
| primary | 60 | unclassified | 10 | service | 2 |

---

## 4. Model

### 4.1 Yol ağı bir graftır

Kavşaklar **node**, yollar **edge**'dir. Graf:

- **yönlüdür**, çünkü tek yönlü yollar vardır,
- **ağırlıklıdır**, edge ağırlığı metre cinsinden uzunluktur,
- **seyrektir**, node başına ortalama yaklaşık 2 edge düşer.

`hazirla.py` graf üzerinde iki işlem yapar:

1. **100 m'den uzun edge'leri böler.** Uzun bir yolun trafiği yalnızca iki ucuna yığılmasın diye.
2. **En büyük güçlü bağlı bileşeni (SCC) tutar.** Güçlü bağlı bileşende her node'dan her node'a yol vardır.
   Haritanın kenarında kesilen yollar ve kopuk parçalar böylece elenir. Node'ların %97,3'ü kalır.

Sonuç: **69.318 node, 133.052 edge.** Otoparklar en yakın node'a bağlanır. Aynı node'a düşenler tek aday
sayılır, böylece 516 otoparktan **500 aday** çıkar.

### 4.2 Mesafe neden kuş uçuşu değil?

İzmit Körfezi'nin iki kıyısı kuş uçuşu yakın, karayoluyla uzaktır. Bölünmüş bir yolun karşı tarafı da
öyledir. Bu yüzden bütün etkilerde **yol mesafesi** kullanılır. Kuş uçuşu mesafe yalnızca otoparkları,
istasyonları, trafoları ve nüfus piksellerini en yakın node'a bağlarken kullanılır.

$d(v, i)$, $v$'den $i$'ye **giden** en kısa yolun uzunluğudur. Yön önemlidir: insanlar istasyona gelir.

### 4.3 Etki mesafeyle yarılanır

Yakındaki bir şey uzaktakinden daha önemlidir. Etki, her $\lambda$ metrede yarıya iner:

$$\text{etki}(d) = 2^{-d/\lambda}$$

$\lambda = 350$ m ise 0 m'de etki 1, 350 m'de 0,5, 700 m'de 0,25'tir. Belli bir uzaklıkta birden sıfıra
düşen bir sınır yoktur, böylece 499 m ile 501 m arasında yapay bir fark oluşmaz.

| Etken | $\lambda$ |
|---|---|
| Trafik, trafo | 200 m |
| Nüfus, ceza | 350 m |
| Kapsama | seçilen talebinki (nüfus için 350 m) |

### 4.4 Etkenler

Her etken $k$ için, her node $v$'nin bir ağırlığı $w_k[v]$ vardır:

| Etken | $w_k[v]$ |
|---|---|
| **Trafik** | $v$'ye bağlı her edge için (yoğunluk × km) / 2 |
| **Nüfus** | $v$'ye en yakın piksellerdeki kişi sayısı (300 m'den uzak pikseller atılır) |
| **Trafo** | $v$'deki trafo sayısı |
| **Ceza** | $v$'deki mevcut istasyon ya da soket sayısı |

Trafiğin uzunlukla çarpılmasının sebebi, bir yolun toplamının kaç parçaya bölündüğüne bağlı kalmamasıdır.

Bir adayın o etkenden aldığı ham değer, çevresindeki ağırlıkların mesafeyle azaltılmış toplamıdır:

$$\text{ham}_k(i) = \sum_{v} w_k[v] \cdot 2^{-d(v,i)/\lambda_k}$$

### 4.5 0-1 arasına getirme

Ham değerlerin birimleri farklıdır: kişi, trafo sayısı, yoğunluk × km. Doğrudan toplanırlarsa büyük sayılı
etken, yüzdesi ne olursa olsun diğerlerini ezer. Bu yüzden her etken adaylar arasındaki en büyük değere bölünür:

$$x_k(i) = \frac{\text{ham}_k(i)}{\max_{j \in \text{adaylar}} \text{ham}_k(j)} \in [0, 1]$$

Bölme node'larda değil **adaylarda**, yani toplama bittikten sonra yapılır. Kullanıcının verdiği yüzdeler
ancak böyle anlamlı kalır.

### 4.6 İstasyonun kendi puanı

$p_k$, kullanıcının $k$ etkenine verdiği yüzdedir:

$$\text{puan}(i) = \sum_{k \ne \text{ceza}} p_k \, x_k(i) \;+\; p_{\text{ceza}} \, \bigl(1 - x_{\text{ceza}}(i)\bigr)$$

**Ceza**, mevcut istasyonlara yakınlığı cezalandırır. Çevresi boş bir aday bu dilimin neredeyse tamamını,
rakibin en yoğun olduğu aday 0 alır. Mevcut istasyonun yanı yasak değildir: orası yeterince iyiyse cezaya
rağmen seçilebilir.

### 4.7 Kapsama

Yakın iki istasyon aynı insanları paylaşır. Kapsama bunu yakalar, çünkü her node **yalnızca en yakın
istasyonuyla ve bir kez** sayılır:

$$C(S) = \sum_{v} w[v] \cdot 2^{-\min_{i \in S} d(v,i)/\lambda}$$

$w$, varsayılan olarak nüfustur. Trafik değil nüfus kullanılmasının sebebi şudur: nüfus paylaşılır, ama yoğun
bir yolda durmak her istasyon için ayrı ayrı avantajdır.

0-1 arasına getirmek için aşılamayacak bir üst sınıra bölünür. Bir küme, istasyonlarının tek başlarına
kapsadıklarının toplamından fazlasını kapsayamaz:

$$C(S) \le \sum_{i \in S} C(\{i\}) \le C_{\max} := \text{tek başına en iyi } K \text{ adayın kapsamalarının toplamı}$$

### 4.8 Kümenin puanı

$$\boxed{F(S) = \frac{1}{K} \sum_{i \in S} \text{puan}(i) \;+\; p_{\text{kapsama}} \cdot \frac{C(S)}{C_{\max}}}$$

Yüzdelerin toplamı 100 olduğu için $0 \le F(S) \le 100$. Pratikte 100'e ulaşılmaz: bunun için her istasyonun
bütün etkenlerde birinci olması gerekirdi.

**Puanlar yalnızca aynı girdi içinde karşılaştırılabilir.** K ya da yüzdeler değişince puanın anlamı da değişir.

### 4.9 Küçük bir örnek

`algorithm/test.in`'de 5 node, iki aday (3 ve 4) ve %100 ağırlıklı tek bir etken var. Etkenin tamamı (1024) node 0'da,
$\lambda = 20$ m.

- Node 4'e yol 0 → 4: 20 m. Ham değer $1024 \cdot 2^{-20/20} = 512$.
- Node 3'e yol 0 → 1 → 2 → 3: 45 m. Ham değer $1024 \cdot 2^{-45/20} \approx 215{,}27$.
- En büyüğe bölünce node 4 **100**, node 3 $100 \cdot 215{,}27 / 512 \approx$ **42,04** puan alır.

---

## 5. Teori

### 5.1 Maximum coverage ile ilişkisi

**Maximum coverage** problemi şudur: elimizde kümeler var, K tanesini seçerek olabildiğince çok elemanı kapla.

| Maximum coverage | Bu proje |
|---|---|
| Eleman | Node |
| Elemanın ağırlığı | Node'daki nüfus |
| Küme | Bir adayın eriştiği node'lar |
| K küme seç | K istasyon seç |

Bizdeki fark, bir node'un "kapsandı / kapsanmadı" yerine mesafeye göre **kısmen** kapsanmasıdır.

### 5.2 Problem NP-zordur

Kümenin en iyisini her zaman hızlıca bulan bir algoritma beklemiyoruz. Bunu bilinen NP-zor bir problemden,
**dominating set**'ten indirgeyerek gösterebiliriz.

> **Dominating set:** Bir grafta, diğer her node'un en az bir seçilmiş komşusu olacak şekilde K node seçilebilir mi?

Verilen yönsüz grafın her edge'ini iki yönlü ve 1 uzunluğunda yapalım. Her node aday, her node'un ağırlığı 1,
kapsama yüzdesi 100 olsun. O zaman:

- Seçilen K node'un her biri tam 1 katkı yapar.
- Seçilmeyen bir node en yakın istasyona en az 1 uzaklıktadır, katkısı en fazla $2^{-1/\lambda}$'dır. Bu değere
  ancak seçilmiş bir **komşusu varsa** ulaşır.

Yani $C(S) = K + (n-K) \cdot 2^{-1/\lambda}$ olması, $S$'nin bir dominating set olmasıyla eşdeğerdir. Bizim
problemi hızlı çözebilseydik dominating set'i de hızlı çözerdik. ∎

### 5.3 Azalan verim: submodularity

$C(S)$'nin iki önemli özelliği vardır:

- **Monotonluk:** İstasyon eklemek kapsamayı azaltmaz.
- **Submodularity (azalan verim):** Aynı istasyonu daha kalabalık bir kümeye eklemek, daha az şey katar.
  $A \subseteq B$ ve $i \notin B$ için

$$C(A \cup \{i\}) - C(A) \;\ge\; C(B \cup \{i\}) - C(B)$$

**Neden?** $a_{vi} = 2^{-d(v,i)/\lambda}$ yazalım. O zaman $C(S) = \sum_v w[v] \max_{i \in S} a_{vi}$ olur. Tek bir
node için $i$'nin katkısı $\max(0,\; a_{vi} - \max_{j \in S} a_{vj})$'dir. Küme büyüdükçe içteki maksimum büyür,
katkı küçülür. Negatif olmayan ağırlıklarla toplamak bunu bozmaz. ∎

$F$'nin diğer terimi $\frac{1}{K}\sum \text{puan}(i)$, sabit K için her istasyona ayrı ayrı eklenen negatif olmayan bir
sayıdır. Dolayısıyla $F$ de monoton ve submodular'dır.

**Sonucu:** Nemhauser, Wolsey ve Fisher'ın (1978) teoremine göre, her adımda en çok kazandıran istasyonu ekleyen
**greedy** algoritma, böyle bir fonksiyonda en iyi puanın en az $1 - 1/e \approx \%63$'ünü garanti eder. Greedy
şu an kodda yoktur; ileride karşılaştırma için eklenebilir.

### 5.4 Simulated annealing

Yalnızca iyileştiren adımları kabul eden bir arama, ilk karşılaştığı tepede takılır. Bu tepe en yükseği
olmayabilir. **Simulated annealing** (tavlama benzetimi) başlarda kötüleştiren adımları da bazen kabul eder,
zamanla seçici hale gelir. Adını metalin yavaş soğutularak düzenli bir yapıya oturtulmasından alır.

**Durum:** seçilmiş K istasyon.
**Komşu durum:** seçilenlerden rastgele biri çıkar, seçilmeyenlerden rastgele biri girer. Her durumun
$K(A-K) = 10 \cdot 490 = 4900$ komşusu vardır. En fazla K takasla her kümeden her kümeye gidilebilir.
**Kabul kuralı (Metropolis):** $\Delta = F(\text{yeni}) - F(\text{eski})$ için

$$P(\text{kabul}) = \begin{cases} 1 & \Delta > 0 \\ e^{\Delta/T} & \Delta \le 0 \end{cases}$$

**Soğuma:** her adımda $T \leftarrow u \cdot T$.

Sıcaklık sabit tutulsaydı, uzun vadede bir $S$ kümesinde bulunma olasılığı $e^{F(S)/T}$ ile orantılı olurdu
(Boltzmann dağılımı). $T$ büyükken bütün kümeler birbirine yakın olasılıktadır, $T$ küçüldükçe olasılık en
yüksek puanlı kümelerde toplanır.

**Sıcaklık puan farklarıyla aynı ölçekte olmalıdır.** İzmit'te, K = 10 için tipik bir takas puanı yaklaşık 0,9
değiştirir. Böyle bir kötüleşmenin kabul olasılığı:

| T | 1000 | 3 | 1 | 0,1 | 0,001 |
|---|---|---|---|---|---|
| $e^{-0{,}9/T}$ | 0,999 | 0,74 | 0,41 | 0,0001 | ≈ 0 |

T = 1000'de arama rastgele gezinir, T = 1'de biterse hiçbir yere yerleşemez. Bu yüzden 3'ten 0,001'e soğutuyoruz.
Farkı ölçtük (kapsama %40, aynı adım sayısı): 1000 → 1 aralığında en iyi puan 49-50, 3 → 0,003 aralığında 58,5-58,7
çıktı.

**Garanti:** Simulated annealing'in en iyiyi bulacağı ancak pratikte kullanılamayacak kadar yavaş bir soğumada
kanıtlanmıştır (Hajek, 1988). Bizim soğumamız hızlıdır, yani sonuç kanıtlanmış en iyi değildir. Güvenimiz
[doğrulama](#7-doğrulama) testlerinden gelir.

---

## 6. Algoritma ve kod

### 6.1 Girdi formatı

```
node_sayisi edge_sayisi etken_sayisi aday_sayisi K
λ yuzde w[0] w[1] ... w[n-1]        her etken için bir satır (ceza: yüzde negatif)
λ yuzde w[0] w[1] ... w[n-1]        kapsama
nereden nereye uzunluk              her edge için bir satır
aday_0 aday_1 ...
```

Eksi işareti yalnızca etkenin ceza olduğunu belirtir. Program, yüzdelerin mutlak değerlerinin toplamının 100
olduğunu kontrol eder. Yüzdesi 0 olan etkenler dosyaya yazılmaz.

### 6.2 Hazırlık (`Preprocess`)

Her aday için bir **Dijkstra** çalışır ve o adaya her node'dan olan mesafeyi bulur. İnsanlar istasyona geldiği için
edge'ler **ters çevrilir**: ters grafta istasyondan $v$'ye olan mesafe, gerçek grafta $v$'den istasyona olan
mesafedir. Böylece her node'dan ayrı bir arama yapmak gerekmez.

Aynı geçişte etkenlerin ham değerleri de toplanır. Mesafeler `dist[aday][node]` tablosunda saklanır. Tablo
500 × 69.318 `double`, yani yaklaşık 277 MB'tır.

### 6.3 Puan hesaplama

Simulated annealing on binlerce kümeye puan verir, dolayısıyla her şeyi bu fonksiyonun hızı belirler.

| Fonksiyon | Yöntem | Karmaşıklık | Süre (K = 10) |
|---|---|---|---|
| `calculate_score` | Bütün istasyonlardan aynı anda başlayan (multi-source) Dijkstra | $O((n+m)\log n)$ | ~17 ms |
| `calculate_score_fast` | Tablodan, her node için K mesafenin en küçüğü | $O(nK)$ | ~1,2 ms |

K = 10 için $K$ ile $\log_2 n \approx 16$ birbirine yakındır, yani hız farkı karmaşıklıktan gelmez. Dijkstra her
adımda heap kullanır ve belleğin dağınık yerlerine erişir; tablo ise baştan sona sırayla okunur.

Süreler rastgele kümelerde ölçüldü. Arama sırasında art arda gelen kümelerin 9 istasyonu ortak olduğu ve satırları
bellekte hazır beklediği için hızlı sürüm daha da hızlanır.

Yavaş sürüm, hızlı sürümün doğruluğunu kontrol etmek için tutulur.

### 6.4 Arama

**K = 1 (`Solution_k1`):** 500 adayın hepsi denenir. Sonuç kesin olarak en iyisidir.

**K > 1 (`SolutionGeneral`):**

```
S = ilk K aday,  T = 3
T > 0,001 olduğu sürece:
    S' = S'den rastgele bir istasyon çıkar, dışarıdan rastgele bir aday ekle
    F(S') şimdiye kadarki en iyiyse sakla
    F(S') > F(S) ise ya da e^((F(S') - F(S)) / T) olasılıkla:  S = S'
    T = T * (1 - 0,0001)
en iyiyi döndür
```

Adım sayısı $\ln(3/0{,}001) / 10^{-4} \approx 80.000$'dir. Son durum değil, yol boyunca görülen **en iyi** durum
döndürülür.

### 6.5 Toplam maliyet

$A$ aday sayısı, $W$ etken sayısı, $I$ adım sayısı olmak üzere:

| Aşama | Karmaşıklık |
|---|---|
| Hazırlık | $O(A \cdot ((n + m)\log n + nW))$ |
| Arama | $O(I \cdot nK)$ |
| Bellek | $O(An)$ |

İzmit'te K = 10 için bütün program yaklaşık 45 saniye sürer ve en fazla 570 MB bellek kullanır.

---

## 7. Doğrulama

Testler güncel kodla, bağımsız olarak yazılmış ayrı bir Python hesabına karşı yapıldı.

| Test | Sonuç |
|---|---|
| Yavaş ve hızlı puan fonksiyonu, kaba kuvvetle: 600 rastgele küçük graf (en fazla 8 node, K = 1-3, cezalı, ulaşılamayan node'lu, tekrarlı adaylı) | 600 / 600 |
| K = 1 çözümü, kaba kuvvetle | 600 / 600 |
| Bellek ve tanımsız davranış denetimi (AddressSanitizer, UBSan) | temiz |
| Simulated annealing, kaba kuvvetle: İzmit'ten rastgele 20 aday, K = 3, 1140 kümenin hepsi | 6 farklı aday grubunun 6'sında en iyi bulundu |
| `hazirla.py` + C++, İzmit'in 500 adayında K = 1 puanları, ayrı bir hesapla | fark < 10⁻¹⁰ |
| Edge bölmeden önceki SCC, `veri_cek.py` ile `hazirla.py`'de | ikisinde de 66.411 |
| Node'lara bağlanan nüfus | 487.432 / 488.519 (%99,8) |

Edge'leri 100 m yerine 25 m'de bölmek, denenen 60 otoparkın trafik değerini ortanca %1,5, en fazla %8,5 değiştirdi.

---

## 8. Sonuçlar

Aşağıdaki yüzdeler **örnektir**. Farklı öncelikler farklı sonuç verir.

### 8.1 İki yüzde seçiminin karşılaştırılması (K = 10)

| | A | B |
|---|---|---|
| Trafik / nüfus / trafo / ceza / kapsama | 30 / 0 / 10 / 20 / 40 | 20 / 0 / 5 / 15 / 60 |
| Puan (birbiriyle karşılaştırılamaz) | 59,04 | 56,40 |
| En yakın iki istasyon arası (kuş uçuşu) | 108 m | 467 m |
| Kapsama $C(S)$ (mesafeyle azaltılmış kişi) | 43.786 | 50.986 |

A'da istasyonlar aynı bölgeye yığıldı. Sebebi, kapsama dışındaki puanların paylaşılmamasıdır: iyi bir bölgedeki
her otopark tam puan alır. Kapsamanın payı artınca (B) istasyonlar dağıldı ve kapsama %16 arttı.

$C(S)$ "ulaşılan kişi sayısı" değildir. İstasyonun dibindeki bir kişi 1, 350 m ötedeki 0,5 sayılır.

### 8.2 B seçimi

| Node | Enlem | Boylam | A'da da seçildi mi? |
|---|---|---|---|
| 16820 | 40.793622 | 29.977503 | evet |
| 32684 | 40.773990 | 29.980249 | evet |
| 6910 | 40.773135 | 29.974085 | |
| 49098 | 40.770316 | 29.962054 | evet |
| 31937 | 40.770075 | 29.978222 | evet |
| 43859 | 40.766947 | 29.951812 | evet |
| 1821 | 40.766617 | 29.934375 | evet |
| 60352 | 40.764168 | 29.981869 | evet |
| 66448 | 40.763607 | 29.901426 | |
| 38180 | 40.760557 | 29.954455 | |

7 istasyon iki yüzde seçiminde de çıktı. Harita: `harita_60.html`.

---

## 9. Duyarlılık analizi

$\lambda$ mesafeleri ve yol yoğunlukları **bizim tahminlerimizdir**. Biraz yanlış olsalardı yine aynı yerleri seçer
miydik?

`duyarlilik.py` her denemede her $\lambda$'yı ve her yol sınıfının yoğunluğunu ayrı ayrı, en fazla ±%5 rastgele
değiştirir ve bütün hesabı baştan yapar. Sonra her otoparkın kaç denemede seçildiğini sayar.

- **Kullanıcının yüzdeleri değiştirilmez.** Onlar tahmin değil, tercihtir.
- **Koordinatların ortalaması alınmaz.** İki iyi yerin ortası denize düşebilir.
- **Bölge yüzdesi:** Bazen bir otopark yerine 100 m ötedeki komşusu seçilir. Bu, sonucun değiştiği anlamına pek
  gelmez. Bu yüzden 250 m içindeki herhangi bir otoparkın seçildiği denemeler ayrıca sayılır.

Simulated annealing de rastgele olduğu için, ölçülen değişkenliğin küçük bir kısmı ondan gelebilir.

### ±%5 (40 deneme, B seçimi)

| İstasyon | Kaç denemede seçildi? |
|---|---|
| 1821, 6910, 16820, 31937, 32684, 38180, 43859, 49098, 66448 | **%100** |
| 60352 | %72,5 |
| 29867 (40.781814, 29.927150), asıl seçimde yok | %27,5 |

10 istasyonun 9'u bütün denemelerde seçildi. Son yer için iki aday yarışıyor: 60352 ve 29867. Başka hiçbir
otopark seçilmedi.

### ±%20 (40 deneme, B seçimi)

| İstasyon | Seçilme | 250 m içinde |
|---|---|---|
| 1821, 16820, 31937, 38180, 43859, 49098 | **%100** | %100 |
| 32684 | %95 | %100 |
| 6910 | %80 | %95 |
| 60352 | %55 | %70 |
| 66448 | %52,5 | %52,5 |
| 67183 (40.776880, 29.922161), asıl seçimde yok | %37,5 | %37,5 |
| 29867 (40.781814, 29.927150), asıl seçimde yok | %25 | %25 |

Asıl seçimde olmayan 6 otopark daha seçildi, her biri denemelerin en fazla %15'inde. Bir denemede asıl seçimin
ortalama 8,8 istasyonu korundu.

### Yorum

- **8 istasyon sağlamdır:** 1821, 16820, 31937, 38180, 43859, 49098, 32684 ve 6910. Tahminler %20'ye kadar yanlış
  olsa bile bu yerler ya da 250 m içindeki bir komşuları, denemelerin en az %95'inde seçildi.
- **2 istasyon tartışmalıdır:** 60352 ve 66448. Denemelerin yaklaşık yarısında seçildiler. Yerinde inceleme
  yapılırken 67183 ve 29867 de yanlarında değerlendirilmelidir.

Bu sonuç yalnızca $\lambda$ ve yol yoğunluğu tahminlerini sınar. Verideki eksikleri (ör. OpenStreetMap'te olmayan
otoparklar) ya da modelin kendisini sınamaz. Tablolar: `duyarlilik_5.csv`, `duyarlilik_20.csv`.

---

## 10. Varsayımlar ve sınırlar

- **Trafik tahmindir.** Yol sınıfından türetilir, sayım değildir. Gerçek veri bulunursa yalnızca `hazirla.py`'deki
  yoğunluk tablosu değişir.
- **Nüfus da bir model tahminidir** ve insanların yaşadığı yeri gösterir, gündüz bulundukları yeri değil.
- **$\lambda$ değerleri ve yüzdeler varsayımdır.** İlkinin etkisi bölüm 9'da ölçülmüştür.
- **Trafo verisi eksiktir.** OpenStreetMap'te bölge için yalnızca 25 trafo var. Trafoya yakınlık, gerçek bağlantı
  maliyetini ya da trafonun boş kapasitesini göstermez.
- **Kapasite yoktur.** Bir istasyon, çevresindeki herkese yetebilir sayılır. Soket sayısı ve bekleme süresi
  yeni istasyonlar için modellenmemiştir.
- **Maliyet yoktur.** Kira, kurulum ve elektrik fiyatı bilinmediği için sonuç "en kârlı yer" değildir.
- **Otoparkın uygunluğu kontrol edilmez.** Mülkiyet, izin ve boş alan yerinde incelenmelidir. OpenStreetMap'te
  olmayan otoparklar aday değildir.
- **Otoparklar en yakın node'a bağlanır**, gerçek girişlerine değil.
- **0-1'e getirme görelidir.** Bir adayın puanı, diğer adayların kim olduğuna bağlıdır. Tek bir aşırı aday,
  diğerlerinin o etkendeki farklarını küçültür.
- **K > 1 sonucunun en iyi olduğu kanıtlanmamıştır.**

Sonuç bir karar değil, yerinde incelenecek yerler için bir **öneri listesidir**.

---

## 11. Sözlük

| Terim | Anlamı |
|---|---|
| Aday | İstasyon kurulabilecek otopark |
| Node, edge | Grafın düğümü (kavşak) ve kenarı (yol parçası) |
| K | Kurulacak yeni istasyon sayısı |
| $S$ | Seçilen K istasyonluk küme |
| $\lambda$ | Yarılanma mesafesi: etkinin yarıya indiği uzaklık |
| Kapsama | Her node'un, en yakın istasyonuyla bir kez sayıldığı etken. Kodda `capacity` |
| Ceza | Mevcut istasyonlara yakınlığın puanı düşürmesi |
| SCC | Güçlü bağlı bileşen: her node'dan her node'a yol olan parça |
| Dijkstra | Bir node'dan diğerlerine en kısa yolları bulan algoritma |
| Brute force | Bütün olasılıkları deneyen, yavaş ama kesin yöntem |
| Submodular | Azalan verim özelliği olan küme fonksiyonu |
| Simulated annealing | Başta kötü adımları da kabul edip zamanla seçicileşen rastgele arama |

---

## 12. Kaynaklar

**Veri**

- Yollar, otoparklar, trafolar: © OpenStreetMap katkıcıları, ODbL. <https://www.openstreetmap.org/copyright>
- Nüfus: WorldPop, R2025A sürümü, 2025, 100 m, CC BY 4.0. <https://www.worldpop.org>
- Mevcut istasyonlar: EPDK, Şarj İstasyonları servisi, 24 Aralık 2026'da alındı.
  <https://apigateway.epdk.gov.tr/sarjIstasyonlari>

**Teori**

- E. W. Dijkstra (1959). *A note on two problems in connexion with graphs.* Numerische Mathematik 1.
- G. L. Nemhauser, L. A. Wolsey, M. L. Fisher (1978). *An analysis of approximations for maximizing submodular
  set functions—I.* Mathematical Programming 14.
- S. Kirkpatrick, C. D. Gelatt, M. P. Vecchi (1983). *Optimization by simulated annealing.* Science 220.
- B. Hajek (1988). *Cooling schedules for optimal annealing.* Mathematics of Operations Research 13.
- cp-algorithms, *Simulated Annealing.* <https://cp-algorithms.com/num_methods/simulated_annealing.html>
