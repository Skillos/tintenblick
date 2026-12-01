// Tintenblick-Dock: Tischständer für den Kindle Paperwhite 3
// Kindle wird von oben eingestellt, steht auf zwei seitlichen Auflagen über einem Kabelschacht.
// Das Kabel läuft durch einen unten offenen Tunnel nach hinten und lässt sich jederzeit herausnehmen.
// Alle Maße in mm. Druck: liegend auf der Unterseite, ohne Stützen.

/* [Kindle] */
kindle_w = 117;        // Breite
kindle_h = 169;        // Höhe
kindle_t = 9;          // Dicke
display_from_bottom = 28;  // Unterkante Kindle bis Unterkante Display
tol = 0.6;             // Luft je Seite

/* [Kabel] */
cable_space_h = 30;    // Platz unter dem Kindle für Stecker inkl. Kabelbogen
cable_d = 4;           // Kabeldicke
well_w = 50;           // Breite des Kabelschachts unter dem Stecker
usb_left = 40;         // Abstand linke Kindle-Kante bis linke Kante des Steckers (von vorn gesehen)
usb_w = 11;            // Breite des Steckers (Knickschutz)
usb_offset = usb_left + usb_w / 2 - kindle_w / 2;  // Versatz zur Mitte (+ = rechts)

/* [Form] */
tilt = 15;             // Neigung nach hinten
lip_cover = 18;        // wie viel vom Kindle-Unterrand die Frontlippe verdeckt (< display_from_bottom)
lip_t = 4.5;           // Wandstärke der Frontlippe
side_wall = 5;         // seitlicher Rand neben dem Kindle
depth = 82;            // Tiefe des Sockels
back_low = 7;          // Höhe des Sockels an der Hinterkante
rest_ratio = 0.5;      // Lehnenhöhe als Anteil der Kindle-Höhe
rest_t = 8;            // Lehnenstärke
rest_inset = 15;       // Lehne je Seite schmaler als der Kindle
r_edge = 8;            // Kantenradius im Profil
r_corner = 12;         // Eckradius im Grundriss
scoop_depth = 5;       // Griffmulde in der Frontlippe (0 = keine)
scoop_r = 70;          // Radius der Griffmulde

show_kindle = false;   // nur für Ansichten
$fn = 64;
s = sin(tilt); c = cos(tilt);

well = cable_space_h;                      // Höhe Kindle-Unterkante über dem Tisch
lip_z = well + lip_cover * c;              // Höhe der Frontlippe
yk = lip_t + tol;                          // Vorderkante Kindle (unten)
width = kindle_w + 2 * (side_wall + tol);

assert(lip_cover < display_from_bottom, "Die Lippe würde ins Display ragen");

// Seitenprofil (y = Tiefe nach hinten, z = Höhe), weich gerundet
module round2d(r) { offset(r = r) offset(delta = -r) children(); }

module base_profile() {
    round2d(r_edge) polygon([
        [0, 0], [2, lip_z], [yk + kindle_t + 16, lip_z],
        [depth, back_low], [depth, 0]
    ]);
}

module rest_profile() {
    // Innenseite der Lehne liegt an der Kindle-Rückseite an
    by = yk + (kindle_t + tol) * c;  bz = well - (kindle_t + tol) * s;
    u_top = kindle_h * rest_ratio;
    u_bot = -bz / c;                          // bis zum Tisch verlängert
    p = [by + s * u_bot, 0];
    q = [by + s * u_top, bz + c * u_top];
    round2d(min(r_edge, rest_t / 2 - 0.5)) polygon([
        p, q, q + rest_t * [c, -s], p + [rest_t / c, 0]
    ]);
}

module footprint(h) {
    linear_extrude(h) offset(r = r_corner) offset(delta = -r_corner)
        translate([-width / 2, 0]) square([width, depth]);
}

module body() {
    intersection() {
        union() {
            rotate([90, 0, 90]) translate([0, 0, -width / 2]) linear_extrude(width) base_profile();
            rw = kindle_w - 2 * rest_inset;
            rotate([90, 0, 90]) translate([0, 0, -rw / 2]) linear_extrude(rw) rest_profile();
        }
        footprint(400);
    }
}

// Raum für den Kindle (nach oben offen)
module kindle_slot() {
    translate([0, yk, well]) rotate([-tilt, 0, 0])
        translate([-(kindle_w / 2 + tol), -tol, 0])
            cube([kindle_w + 2 * tol, kindle_t + 2 * tol, 400]);
}

// Kabelschacht unter dem Kindle und Tunnel nach hinten (unten offen)
module cable_space() {
    translate([usb_offset - well_w / 2, yk - tol, -1])
        cube([well_w, kindle_t + 2 * tol + 6, well + 1.5]);
    tw = cable_d + 4;
    translate([usb_offset - tw / 2, yk, -1]) cube([tw, depth + 2, cable_d + 6]);
    // weicher Übergang Schacht -> Tunnel
    translate([usb_offset, yk + kindle_t + 6, -1]) scale([well_w / 2, 14, 1])
        cylinder(r = 1, h = cable_d + 6);
}

color("#3d3d3d") difference() {
    body();
    kindle_slot();
    cable_space();
    if (scoop_depth > 0)
        translate([0, -1, lip_z + scoop_r - scoop_depth]) rotate([-90, 0, 0])
            cylinder(r = scoop_r, h = yk + 2, $fn = 180);
}

// Vorschau des Kindle (nur im Editor, %-Modifier wird nicht exportiert)
if (show_kindle) translate([0, yk, well]) rotate([-tilt, 0, 0]) translate([-kindle_w / 2, 0, 0]) {
    color("#1c1c1c") cube([kindle_w, kindle_t, kindle_h]);
    color("#e8e6df") translate([(kindle_w - 91) / 2, -0.2, display_from_bottom]) cube([91, 0.3, 122]);
}
