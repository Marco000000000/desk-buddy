# Stampare il case con Cura (Voxelab Aquila C2)

## Una volta sola: la stampante in Cura

1. Installa UltiMaker Cura e aprilo.
2. Aggiungi stampante → **Aggiungi una stampante non in rete** → Creality3D → **Creality Ender-3 Pro**
   (stessa meccanica e stesso piano della Aquila C2: 220 × 220 × 250 mm). Chiamala "Aquila C2".
3. Preferenze → Configura Cura → **Profili** → **Importa** e scegli i tre file `.curaprofile` di questa cartella:
   - `Desk Buddy - Test primo strato`
   - `Desk Buddy - Case PLA`
   - `Desk Buddy - Case con supporti (3A)`
   (Se Claude ha già configurato Cura per te, li trovi già nel menu dei profili.)
4. Materiale: **Generic PLA**, ugello **0,4 mm**.

## Per ogni stampa

1. Trascina lo STL in Cura (sono già girati nel verso giusto: **non ruotarli**).
2. In alto a destra scegli il profilo della tabella.
3. **Slice** → **Salva su disco** (sulla microSD) → stampa dalla microSD.

| File | Quanti | Profilo | Note |
|---|---|---|---|
| `test_primo_strato_220.stl` | 1 | Test primo strato | 5 minuti, serve a controllare il livellamento |
| `stl/1_cornice.stl` | 1 | Case PLA | il pezzo più importante: faccia davanti sul piatto, guarda bene il primo strato |
| `stl/2_separatore.stl` | 1 | Case PLA | si può stampare insieme ai piedini |
| `stl/3B_coperchio_piedini_girevoli.stl` | 1 | Case PLA | consigliato come primo coperchio |
| `stl/3B_piedino_x2.stl` | **2** | Case PLA | in Cura: tasto destro → Moltiplica → 1 copia in più |
| `stl/3C_coperchio_semplice.stl` | 1 | Case PLA | solo se vuoi la variante C |
| `stl/3C_supporto_separato.stl` | 1 | Case PLA | solo per la variante C |
| `stl/3A_coperchio_piede_fisso.stl` | 1 | **Case con supporti (3A)** | stampa sulla base, con supporti dentro il vano: toglili con una pinza |

## Cosa c'è nei profili

| | Test | Case PLA | Con supporti |
|---|---|---|---|
| Strato | 0,2 mm (primo 0,3) | 0,2 mm (primo 0,24) | come Case PLA |
| Ugello / piano | 215 → 210 °C / 60 °C | 215 → 210 °C / 60 °C | uguale |
| Velocità | primo strato 20 mm/s | 50 mm/s, primo strato 20 | uguale |
| Pareti / sopra / sotto | – | 3 / 5 / 4 | uguale |
| Riempimento | – | 20 % gyroid | uguale |
| Adesione | skirt | brim 5 mm | brim 5 mm |
| Supporti | no | no | sì, ovunque, oltre 55° |
| Retrazione | 5 mm a 40 mm/s (tubo bowden) | uguale | uguale |
| Ventola | piena dal 4° strato | uguale | uguale |

Se i pezzi si staccano: piano a 65 °C. Se fanno troppi fili: retrazione 6 mm.
Se le pareti sono ruvide o fa molti fili: ugello a 205 °C. Se gli strati si staccano tra loro: 215 °C. Il brim si stacca con le unghie o un cutter.

## Impostazioni della stampante (Preferenze → Stampanti → Impostazioni macchina)

**Scheda Stampante**

| Voce | Valore |
|---|---|
| Larghezza (X) / Profondità (Y) / Altezza (Z) | 220 / 220 / 250 mm |
| Forma piano | Rettangolare, origine al centro: **no**, piano riscaldato: **sì** |
| Tipo G-code | Marlin |
| Testina X min / Y min / X max / Y max | -26 / -32 / 32 / 34 |
| Altezza gantry | 25 mm |
| Numero di estrusori | 1 |

**G-code iniziale** (sostituisci tutto):

```
; Voxelab Aquila C2 - Desk Buddy
M140 S{material_bed_temperature_layer_0} ; scalda il piano
M104 S150 ; preriscalda l'ugello senza farlo colare
G92 E0
G28 ; home
M190 S{material_bed_temperature_layer_0} ; aspetta il piano
M109 S{material_print_temperature_layer_0} ; aspetta l'ugello
G1 Z2.0 F3000
G1 X0.1 Y20 Z0.3 F5000.0 ; linea di spurgo sul bordo sinistro
G1 X0.1 Y200.0 Z0.3 F1500.0 E15
G1 X0.4 Y200.0 Z0.3 F5000.0
G1 X0.4 Y20 Z0.3 F1500.0 E30
G92 E0
G1 Z2.0 F3000
```

**G-code finale** (sostituisci tutto):

```
G91 ; movimenti relativi
G1 E-2 F2700 ; ritrae un po'
G1 E-2 Z0.2 F2400
G1 X5 Y5 F3000
G1 Z10 ; alza l'ugello
G90
G1 X0 Y220 F3000 ; porta il piano in avanti per togliere il pezzo
M106 S0 ; ventola spenta
M104 S0 ; ugello spento
M140 S0 ; piano spento
M84 X Y E ; motori liberi (Z resta bloccato)
```

**Scheda Estrusore 1**

| Voce | Valore |
|---|---|
| Diametro ugello | 0,4 mm |
| Diametro filamento compatibile | 1,75 mm |
| Offset ugello X / Y | 0 / 0 |
| Numero ventola di raffreddamento | 0 |
| G-code iniziale / finale estrusore | vuoti |

## Stampare dal PC via USB (senza microSD)

Si può: Cura ha la stampa via USB.

1. Collega la stampante al PC con il cavo USB e accendila.
2. In Cura, nella scheda **Monitor**, la stampante compare come collegata. Da lì vedi le temperature, puoi
   preriscaldare e muovere gli assi. Se non compare, chiudi e riapri Cura; se ancora niente, installa il driver
   **CH340** (molte di queste stampanti lo usano).
3. Dopo **Slice**, il pulsante in basso diventa **Stampa tramite USB**.

Attenzioni:
- per tutta la stampa il PC deve restare acceso, **senza standby né sospensione** (Impostazioni di Windows →
  Alimentazione → "Mai"), e Cura deve restare aperto;
- se il PC rallenta molto (giochi, compilazioni) la stampa può fermarsi un attimo e lasciare un difetto;
- per le stampe lunghe (la cornice e i coperchi durano ore) la microSD resta la scelta più sicura.
