# Kütahya Sofrası

Görsel Programlama dersi için geliştirdiğim bu masaüstü uygulamasında, Kütahya mutfağından yemekler sunan bir restoranın siparişlerini ve ödemelerini takip ediyorum. Aynı masadaki iki müşteriden biri kendi yediklerini ödeyip ayrıldığında diğer müşterinin adisyonu açık kalabiliyor.

**Geliştiren** Gizem Çelik · **Proje türü** Bireysel · **Arayüz** Türkçe

![Ana panelde günlük ciro, masa doluluğu ve açık siparişler](docs/screenshots/panel.png)

[Ekran görüntüleri](#ekran-görüntüleri) · [Kurulum](#kurulum) · [Örnek sipariş](#örnek-sipariş) · [Veritabanı](#veritabanı)

[Türkçe proje raporunu aç (PDF)](docs/Kutahya_Sofrasi_Teslim.pdf)

## Kullanıcılar ve yetkiler

| İşlem | Garson | Yönetici |
| --- | :---: | :---: |
| Menüyü inceleme, masa açma ve sipariş alma | ✓ | ✓ |
| Sipariş notu ekleme, neden belirterek ürün iptal etme | ✓ | ✓ |
| Masa taşıma ve birleştirme | ✓ | ✓ |
| Nakit veya kart ile tam ya da kısmi ödeme alma | ✓ | ✓ |
| İndirim uygulama, ürün ve personel yönetimi | — | ✓ |
| Ciro, satış grafikleri ve işlem geçmişini inceleme | — | ✓ |
| Ödeme geçmişinden PDF adisyon kaydetme ve Excel raporu alma | — | ✓ |

İlk ürünü kaydeden kişi **masa sorumlusu** olur. Başka bir garson aynı masaya ürün ekleyebilir. Ödemeyi kaydeden kişi **ödemeyi alan** alanında ayrıca görünür. Masa boş bir masaya taşındığında sorumlu ve açılış saati korunur. İki siparişli masa birleştirildiğinde hedef masanın sorumlusu ve açılış saati geçerli kalır.

## Kurulum

Windows için Python 3.12, Git ve yerel MongoDB Community Server gerekir. Komutlar PowerShell içindir. MongoDB Compass kayıtları incelemek için isteğe bağlıdır. Arayüzü çalıştırmak için Qt Designer kurulumu gerekmez.

### 1. Projeyi indirin

```powershell
git clone https://github.com/gizemcelik1029/restaurant_app.git
Set-Location restaurant_app
```

Projeyi ZIP olarak indirdiyseniz arşivi çıkarıp PowerShell'i `main.py` dosyasının bulunduğu klasörde açın.

### 2. Sanal ortamı oluşturun ve paketleri kurun

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

Komutlar doğrudan sanal ortamdaki Python'u kullanır. PowerShell'de `Activate.ps1` çalıştırmanız gerekmez.

### 3. MongoDB bağlantısını kontrol edin

Uygulama `mongodb://localhost:27017/` adresine bağlanır. MongoDB'yi Windows hizmeti olarak kurduysanız durumunu `Get-Service MongoDB` ile kontrol edebilirsiniz.

```powershell
.\.venv\Scripts\python.exe database\connection.py
```

Bağlantı başarılı olduğunda terminalde `restaurant_db` adı görünür. İlk kayıt eklendiğinde MongoDB veritabanını oluşturur.

### 4. İlk yöneticiyi oluşturun

Boş bir veritabanında bu komutu bir kez çalıştırın.

```powershell
.\.venv\Scripts\python.exe create_user.py
```

Yönetici adını yazın ve şifreyi iki kez girin. Şifreyi yazarken terminalde karakter görünmez. Hazır bir yönetici şifresi yoktur. Yönetici zaten tanımlıysa bu adımı atlayın.

### 5. Uygulamayı açın

```powershell
.\.venv\Scripts\python.exe main.py
```

Giriş ekranında yalnızca personel şifresi istenir. Yönetici, **Personel** ekranından yeni hesaplar oluşturabilir. Her personelin şifresi farklı olmalıdır.

İlk açılışta 12 masa hazırlanır. Menü ve satış kayıtları yerel veritabanında tutulduğu için yeni kurulumda boş gelir. Örnek ürünleri **Menü Yönetimi → + Ürün ekle** ile oluşturun.

## Örnek sipariş

Bu senaryoda iki kişi aynı masada yemek yer. Biri kendi payını öderken diğeri masada kalır.

1. Yönetici olarak menüye **Cimcik** (Hamur işi, 250 TL) ve **Ayran** (İçecek, 50 TL) ekleyin. İki ürünün de satışta olduğunu kontrol edin.
2. **Masalar** ekranından boş bir masa açın. İki Cimcik ve iki Ayran ekleyin. Adisyon toplamı **600 TL** olur.
3. **Ödeme al → Ürün seçerek öde** seçeneğinden bir Cimcik ve bir Ayran seçin.
4. Seçilen ürünlere %10 indirim uygulayın. Ödeme yöntemini kart olarak seçip tahsilatı onaylayın.
5. Masayı yeniden açın. Bir Cimcik ve bir Ayran kalır. **Raporlar** ekranında ödeme satırına çift tıklayarak adisyonu PDF olarak kaydedebilirsiniz.

| Kontrol | Beklenen değer |
| --- | ---: |
| Seçilen ürünlerin toplamı | 300,00 TL |
| İndirim | 30,00 TL |
| Günlük ciroya eklenen tutar | 270,00 TL |
| Açık masanın kalan hesabı | 300,00 TL |

Ciro yalnızca kaydedilen tahsilatlardan hesaplanır. Kalan ürünler ödendiğinde masa kapanır. Ödeme ekranındaki kişi sayısı, tahsil edilecek tutarın eşit paylaşımını hesaplar. Bölünemeyen kuruşlar paylara dağıtılır.

## Ekran görüntüleri

Görüntüler uygulamanın örnek verilerle çalışan sürümünden alınmıştır. Ana paneldeki ciro, örnek siparişin yanı sıra aynı güne ait diğer tahsilatları da içerir.

### Personel girişi

![Kütahya çini motifli, tek şifre alanlı giriş ekranı](docs/screenshots/giris.png)

### Menü yönetimi

![Menüde yöresel ürünler ve satış fiyatları](docs/screenshots/menu.png)

### Masalar ve siparişler

Masa kartlarında sorumlu personel, geçen süre ve kalan tutar görünür.

![Boş ve dolu masaların durumu](docs/screenshots/masalar.png)

Aynı ürün farklı notlarla ayrı satırlarda tutulabilir. Adet azaltırken veya bir satırı iptal ederken iptal nedeni seçilir. Yönetici bu işlemleri **İşlem Geçmişi** ekranından inceleyebilir.

![Ürün seçerek kısmi ödeme ve indirim](docs/screenshots/odeme.png)

![Kısmi ödeme sonrasında masada kalan bir Cimcik ve bir Ayran](docs/screenshots/adisyon.png)

### İşlem geçmişi

![İptal edilen ürün ve iptal nedeni](docs/screenshots/iptal.png)

### Ödeme geçmişi ve satış grafikleri

Başlangıç ve bitiş günleri rapora dahildir. **Excel’e aktar** seçeneği, günlük özeti ve ödeme ayrıntılarını iki ayrı sayfaya yazar.

![Ödeme geçmişi ve tarih filtresi](docs/screenshots/raporlar.png)

![Nakit ve kart tahsilatlarının dağılımı ile en çok satılan ürünler](docs/screenshots/grafikler.png)

## Veritabanı

| MongoDB koleksiyonu | Tutulan bilgiler |
| --- | --- |
| `users` | Kullanıcı adı, Argon2 şifre özeti, rol ve aktiflik durumu |
| `products` | Ürün adı, kategori, fiyat ve satış durumu |
| `tables` | Masa oturumu, açılış saati, masa sorumlusu ve ödenmemiş ürünler |
| `payments` | Ödenen ürünler, satış anındaki fiyatlar, indirim, tahsilat ve personel |
| `activity` | Masa ve sipariş işlemleri, iptal nedenleri, personel ve işlem zamanı |

Tutarlar tam sayı olarak kuruş cinsinden saklanır. Menüde fiyat değiştiğinde eski tahsilatlar değişmez. İki personel aynı adisyonun farklı kopyalarını düzenlerse uygulama eski kayıt üzerinden yapılan değişikliği durdurur ve masanın yeniden açılmasını ister.

## Kodun yapısı

| Dosya veya klasör | Görevi |
| --- | --- |
| `main.py` | PyQt5 uygulamasını ve giriş penceresini başlatır. |
| `create_user.py` | İlk yönetici hesabını oluşturur. |
| `ui/` | Qt Designer ile hazırlanan giriş ve yönetim paneli formlarını içerir. |
| `views/` | Ekranları, Matplotlib grafiklerini, PDF adisyonu ve pandas ile openpyxl kullanılarak hazırlanan Excel raporunu içerir. |
| `database/` | PyMongo bağlantısını ve restoran işlemlerini yönetir. |
| `assets/` | Giriş görselini ve uygulama simgesini içerir. |

Bu ders projesinde nakit ve kart tahsilatları personelin onayıyla kayda geçer. Uygulama banka veya POS cihazına bağlanmaz. PDF adisyon bilgilendirme amaçlıdır.
