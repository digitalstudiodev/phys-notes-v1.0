from urllib.parse import quote
from django.db import migrations

TITLES = """Optics|Eugene Hecht|Geometric optics|Trace rays through a lens and check where a real image forms.|lens
Waves|Frank S. Crawford Jr.|Oscillations|Listen for beats and predict the envelope frequency before varying the tones.|beats
Computational Physics|Mark Newman|Scientific programming|Compare integration steps and measure how numerical errors accumulate.|numerics
Spacetime Physics|Edwin F. Taylor and John Archibald Wheeler|Special relativity|Draw two events on a spacetime diagram and compare elapsed times.|time
Introduction to Elementary Particles|David Griffiths|Particle physics|Connect measured scattering angles to the momentum transferred in a collision.|scatter
An Introduction to Modern Astrophysics|Bradley Carroll and Dale Ostlie|Stellar physics|Estimate a star’s surface temperature from the peak of its spectrum.|wien
The Physics of Musical Instruments|Neville Fletcher and Thomas Rossing|Acoustics|Change string tension and predict the resulting pitch.|string
Electricity and Magnetism|Edward Purcell and David Morin|Electromagnetism|Relate changing magnetic flux to the direction of an induced current.|faraday
Quantum Computation and Quantum Information|Michael Nielsen and Isaac Chuang|Quantum information|Explore measurement probabilities on a single qubit before studying gates.|qubit
General Relativity|Robert Wald|Gravitation|Compare characteristic horizon radii for objects of different masses.|horizon
Fluid Mechanics|Landau and Lifshitz|Continuum mechanics|Test the limits of steady flow through a narrowing channel.|flow
Statistical Physics of Particles|Mehran Kardar|Statistical mechanics|Compare equilibrium populations as temperature changes.|fermions
Principles of Optics|Max Born and Emil Wolf|Physical optics|Connect the aperture width to the first diffraction minimum.|oneslit
Modern Electrodynamics|Andrew Zangwill|Field theory|Study boundary conditions through polarization and reflection.|brewster
The Oxford Solid State Basics|Steven Simon|Crystal structure|Relate lattice spacing to the angles of diffraction peaks.|bragg
Mathematical Methods for Physicists|Arfken, Weber and Harris|Mathematical physics|Separate a heat equation into spatial modes and compare their decay rates.|heatmode"""


def seed(apps, schema_editor):
    Book=apps.get_model('labs','Book')
    Lesson=apps.get_model('labs','Lesson')
    for i,line in enumerate(TITLES.splitlines()):
        title,author,subject,description,slug=line.split('|')
        if not Book.objects.filter(title=title,author=author).exists():
            Book.objects.create(title=title,author=author,level='Undergraduate' if i<8 else 'Graduate',
                subject=subject,description=description,lesson=Lesson.objects.filter(pk=slug).first(),
                link='https://search.worldcat.org/search?q='+quote(title+' '+author))


class Migration(migrations.Migration):
    dependencies=[('labs','0017_shared_notes')]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
