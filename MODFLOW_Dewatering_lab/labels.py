ERRORS = {
    "abovefloor": (
        "The chosen target lies above the floor. Increase the required drawdown or reduce the excavation depth.",
        "Das Ziel liegt über der Sohle. Absenkung erhöhen oder Baugrubentiefe verringern.",
    ),
    "vertical": (
        "The model top must be above the initial head and floor. Keep the target below the initial head and more than 0.8 m above the highest base.",
        "Die Oberkante muss über Ausgangswasserstand und Sohle liegen. Das Ziel muss unter dem Ausgangswasserstand und mehr als 0,8 m über der höchsten Basis liegen.",
    ),
    "thickness": (
        "The target intersects a lower unit. Reduce tilt or drawdown, increase saturated thickness or use one layer.",
        "Das Ziel schneidet eine tiefere Schicht. Neigung oder Absenkung verringern, Mächtigkeit erhöhen oder eine Schicht wählen.",
    ),
    "gradient": (
        "Reduce the regional gradient or domain length to keep the specified heads between the target and terrain.",
        "Gefälle oder Modelllänge verringern, damit die Randpotenziale zwischen Ziel und Gelände liegen.",
    ),
    "observer": (
        "Move the observation point outside the excavation and away from the boundary.",
        "Messstelle außerhalb der Baugrube mit Abstand zum Modellrand setzen.",
    ),
    "domain": ("Check the domain dimensions or grid size.", "Modellabmessungen und Zellweite prüfen."),
    "polygon": (
        "Use 3–32 distinct vertices. The perimeter may not cross itself.",
        "3–32 verschiedene Eckpunkte verwenden. Der Umriss darf sich nicht selbst schneiden.",
    ),
    "limits": (
        "Keep the outline at least 100 m from the model edges. Enlarge the domain or redraw the pit.",
        "Mindestens 100 m Abstand zum Modellrand einhalten. Bei Bedarf Modellgebiet vergrößern oder Baugrube neu zeichnen.",
    ),
    "small": (
        "Enlarge the pit or refine the grid. At least four cell centres are required.",
        "Baugrube vergrößern oder Netz verfeinern. Mindestens vier Zellzentren sind erforderlich.",
    ),
    "layers": ("Review the layers and conductivity.", "Schichten und Leitfähigkeit prüfen."),
    "large": (
        "More than 415,000 cells. Choose a coarser grid in Aquifer and regional flow or a smaller pit.",
        "Mehr als 415.000 Zellen. Unter Grundwasserleiter und Grundströmung die Zellweite erhöhen oder die Baugrube verkleinern.",
    ),
    "weights": (
        "Use 1–40 wells with nonnegative rates. At least one well must pump.",
        "1–40 Brunnen mit nichtnegativen Raten angeben. Mindestens ein Brunnen muss fördern.",
    ),
    "outside": (
        "Keep wells and their cells outside the pit. Keep at least 50 m from the model edges.",
        "Brunnen samt Modellzellen außerhalb der Baugrube setzen. Mindestens 50 m Abstand zum Modellrand einhalten.",
    ),
    "access": (
        "Move wells and their model cells south of the blocked strip.",
        "Brunnen samt Modellzellen südlich des Sperrbereichs platzieren.",
    ),
    "duplicate": (
        "Two wells occupy the same cell. Move one or refine the grid.",
        "Zwei Brunnen liegen in derselben Zelle. Einen versetzen oder das Netz verfeinern.",
    ),
    "engine": (
        "Cannot start MODFLOW 6. Check the executable and MF6_EXE setting.",
        "MODFLOW 6 kann nicht starten. Programmdatei und MF6_EXE prüfen.",
    ),
    "rate": ("Choose a positive, finite pumping rate.", "Eine positive, endliche Förderrate wählen."),
    "timeout": (
        "Run stopped after 100 s. Try a coarser grid or lower rate.",
        "Lauf nach 100 s beendet. Gröberes Netz oder geringere Entnahme testen.",
    ),
    "convergence": (
        "MODFLOW did not converge or could not read the inputs. Check the log. Try lower rates, more wells or a different solver.",
        "MODFLOW hat keine Lösung gefunden oder konnte die Daten nicht lesen. Protokoll prüfen. Kleinere Raten, mehr Brunnen oder einen anderen Löser testen.",
    ),
    "dry": (
        "A cell dried out or a lower unit lost confinement. The run is excluded. Reduce the rate, spread pumping, or revise layering.",
        "Eine Zelle fiel trocken oder eine tiefere Schicht verlor die vollständige Sättigung. Lauf verworfen. Entnahme verringern, besser verteilen oder Schichten ändern.",
    ),
    "budget": (
        "Water balance or pumping verification failed. Results withheld.",
        "Wasserbilanz oder Fördermengenprüfung fehlgeschlagen. Ergebnisse verworfen.",
    ),
    "bracket": (
        "No verified passing rate was bracketed. Check individual rates and well spacing, then run manually.",
        "Keine gültige Förderrate mit Zielerreichung eingegrenzt. Einzelraten und Abstände prüfen und manuell rechnen.",
    ),
}
