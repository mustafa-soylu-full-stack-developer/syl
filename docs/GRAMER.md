# SYL v2.655 — Resmi Sozdiziimi Referansi

Bu belge `src/syl/engine.py` icindeki Parser sinifi ile uyumlu,
makinece okunabilir bir grameri tanimlar.
Kaynak degistiginde bu belge guncellenmesi gerekir.

## Anahtar Sozcuk Tablosu

| Islev | Turkce | Ingilizce |
|-------|--------|-----------|
| Degisken tanimlama | `TANIMLA` | `LET` |
| Atama operatoru | `<-` | `<-` |
| Yazdirma | `YAZDIR` | `PRINT` |
| Kosul | `EGER` | `IF` |
| Degilse | `DEGILSE` | `ELSE` |
| Dongu | `DONGU ... ICIN` | `FOR ... IN` |
| Blok baslangic | `BASLA` | `BEGIN` |
| Blok bitis | `BITIR` | `END` |
| Fonksiyon | `FONKSIYON` | `FUNC` |
| Donus | `GERI_DON` | `RETURN` |
| Modul bagla | `MODUL_BAGLA` | `IMPORT_MODULE` |
| Ambar ac | `AMBAR_AC` | — |
| Ambara ekle | `AMBARA_AT` | — |
| Ambardan bul | `AMBARDAN_BUL` | — |
| Ambar guncelle | `AMBARA_GUNCELLE` | — |
| Ambar sil | `AMBAR_SIL` | — |

## EBNF Grameri

```ebnf
(* SYL v2.655 — kaynak: src/syl/engine.py *)

program        = { statement } ;

statement      = assignment | print_stmt | if_stmt | loop_stmt
               | func_def | return_stmt | module_import | ambar_stmt
               | expression_stmt ;

assignment     = ( 'TANIMLA' | 'LET' ) , identifier , '<-' , expression , ';'
               | identifier , '<-' , expression , ';' ;

print_stmt     = ( 'YAZDIR' | 'PRINT' ) , '(' , arg_list , ')' , ';' ;

if_stmt        = ( 'EGER' | 'IF' ) , expression , block
                 [ ( 'DEGILSE' | 'ELSE' ) , block ] ;

loop_stmt      = ( 'DONGU' | 'LOOP' ) , identifier ,
                 ( 'ICIN' | 'FOR' | 'IN' ) , expression , block ;

func_def       = ( 'FONKSIYON' | 'FUNC' ) , identifier ,
                 '(' , [ param_list ] , ')' , block ;

return_stmt    = ( 'GERI_DON' | 'RETURN' ) , expression , ';' ;

module_import  = 'MODUL_BAGLA' , string_literal , ';' ;
                 (* Only whitelisted modules allowed *)

block          = ( 'BASLA' | 'BEGIN' ) , { statement } , ( 'BITIR' | 'END' ) ;

expression_stmt = expression , ';' ;

expression     = comparison ;
comparison     = additive , { ( '==' | '!=' | '<' | '>' | '<=' | '>=' ) , additive } ;
additive       = multiplicative , { ( '+' | '-' ) , multiplicative } ;
multiplicative = unary , { ( '*' | '/' | '%' ) , unary } ;
unary          = ( '-' | '!' ) , unary | call ;
call           = primary , { '(' , [ arg_list ] , ')' | '[' , expression , ']' | '.' , identifier } ;
primary        = '(' , expression , ')' | list_literal | dict_literal
               | template_string | string_literal | number_literal
               | bool_literal | none_literal | identifier ;

arg_list       = expression , { ',' , expression } ;
param_list     = identifier , { ',' , identifier } ;
list_literal   = '[' , [ arg_list ] , ']' ;
dict_literal   = '{' , [ kv_pair , { ',' , kv_pair } ] , '}' ;
kv_pair        = string_literal , ':' , expression ;
template_string = '"' , { template_char } , '"' ;
template_char  = '{{' , expression , '}}' | any_char_except_dq ;
string_literal = '"' , { char } , '"' | "'" , { char } , "'" ;
number_literal = digit , { digit } , [ '.' , digit , { digit } ] ;
bool_literal   = 'True' | 'False' ;
none_literal   = 'None' ;
identifier     = letter , { letter | digit | '_' } ;
comment        = '#' , { any_char } , newline ;
```

## Calisma Sinirlari

| Sinir | Deger |
|-------|-------|
| MAX_SOURCE_BYTES | 64 KB |
| MAX_OUTPUT_BYTES | 64 KB |
| MAX_LOOP_ITEMS | 10,000 |
| MAX_CALL_DEPTH | 100 |

## Hata Bicimi

Parser hatalari `SylError` ile bildirilir:

```
SylError: <mesaj> (satir <N>)
```

Sutun numarasi henuz uygulanmamistir (yol haritasi maddesi).

## Bilinen Eksikler (Yol Haritasi)

- Sutun numarasi hata mesajlarinda yok
- Error pointer (^) gostergesi yok
- Birden fazla dongu degiskeni desteklenmiyor
- try/except bloku yok
- Anonim fonksiyon/lambda yok