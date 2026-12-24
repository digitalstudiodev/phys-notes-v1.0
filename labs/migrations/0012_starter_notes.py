from django.db import migrations
GUIDES=[
('How to read a graph','error fall numerics',"""## Start with the axes
Read each label aloud, including the unit. In a distance-versus-time graph, moving right by one grid unit might mean one second, while moving up might mean five meters. Steepness depends on both scales.

## Compare equal time intervals
For a stone released from rest, the downward distance is approximately 4.905t² meters. At 1 s it has fallen 4.905 m. At 2 s it has fallen 19.62 m. In the second second alone it travels 14.715 m.

## Try it
Record three readings in Free fall. Divide each change in distance by the matching time interval. The result is an average speed in m/s. What feature of the curve tells you that this speed is increasing?"""),
('Drawing a force diagram','ramp atwood turn',"""## Choose one object
Imagine drawing a boundary around a block on a smooth ramp. Earth pulls the block downward and the surface pushes perpendicular to the ramp. Those two interactions give the two force arrows.

## Choose the axes
Put one axis along the ramp. The component of gravity along it is mg sin θ. The perpendicular component is balanced by the normal force. The components replace the original weight arrow when you add forces.

## Check a limiting case
At zero degrees there is no downhill component. At 30° the acceleration is half of g. Change the angle in the ramp lab and check both predictions."""),
('Energy as a bookkeeping tool','springwork rolling stick',"""## Define the system
Choose the objects included in your calculation. When a hand stretches a spring slowly, the hand does work and the spring gains stored energy.

## Read work from a graph
A spring with k = 120 N/m reaches 24 N at 0.20 m. The force rises linearly, so its average is 12 N. The area under the force graph gives 12 N × 0.20 m = 2.4 J.

## Follow the energy
In a rolling ball, energy appears in forward motion and rotation. In a collision where two carts stick, some kinetic energy becomes internal energy. Write down the forms present before and after each experiment."""),
('Electric fields and voltage','electric voltage parallel',"""## Force versus energy
Electric field tells you the force per unit positive charge at a point. Electric potential tells you the potential energy per unit charge relative to a chosen reference.

## Check the units
Field has units N/C, also written V/m. Potential has units V, or J/C. Moving a charge of 2 C across a potential change of 3 V changes its potential energy by 6 J.

## Compare the shapes
For one positive point charge, doubling distance halves the potential and quarters the field. Use the two labs to test these ratios. The field points in the direction of decreasing potential."""),
('Heat, temperature and energy','calorimetry gas carnot',"""## Three different questions
Temperature describes thermal state. Internal energy depends on how much material you have and its microscopic state. Heat is energy transferred because of a temperature difference.

## Mix two samples
Combine equal masses of water at 20°C and 80°C in an insulated cup. If the cup absorbs negligible energy, the hot water loses exactly what the cooler water gains. With equal heat capacities, both reach 50°C.

## Change one condition
Double only the mass of hot water. Predict which starting temperature the result approaches, then try the calorimetry lab. Explain why the answer stays between the initial temperatures."""),
('Pressure and flowing water','depth nozzle jet',"""## Pressure at rest
Water pressure increases with depth because a deeper point supports more water above it. Each meter of freshwater adds about 9.81 kPa of gauge pressure.

## Flow through a pipe
For steady flow of an incompressible liquid, equal volumes cross each section in equal times. Volume per second is area times mean speed. Halving the radius leaves a quarter of the area.

## Test a prediction
Use the nozzle lab to compare two radii. Then use the tank lab to investigate a different question, how height affects the speed at a small opening. Identify which quantity is fixed in each model."""),
('Time, light and reference frames','time velocityadd metric',"""## Identify the events
Take two ticks of one moving clock. The clock is present at both events, so it measures the proper time. A lab observer assigns different positions to those ticks.

## Work one case
At 0.6 times light speed the factor 1/√(1 − 0.6²) is 1.25. Four seconds on the moving clock correspond to five seconds of lab coordinate time.

## Check the model
Start with zero relative velocity. The clocks agree. Raise the speed and record the factor. Then use relativistic velocity addition to test whether adding two sublight speeds can exceed the speed of light."""),
('Reading a spectrum','atom zeeman wien',"""## A pattern in light
A spectrometer separates light by wavelength. A hot, dense emitter can produce a broad continuum. Excited atoms in a dilute gas emit narrow lines associated with differences between allowed energies.

## Connect color to energy
Photon energy is hc/λ. A 400 nm photon carries twice the energy of an 800 nm photon. A short wavelength therefore represents a large energy gap.

## Choose the right measurement
For a nearly thermal source, the peak of the continuum can help estimate temperature. To study magnetic splitting, inspect the spacing within a group of lines. Compare the Wien and Zeeman labs.""")]
def seed(apps,editor):
    Note=apps.get_model('labs','Note')
    Lesson=apps.get_model('labs','Lesson')
    for title,keys,body in GUIDES:
        n=Note.objects.create(title=title,course='Physics foundations',public=True,body=body)
        n.lessons.set(Lesson.objects.filter(pk__in=keys.split()))
class Migration(migrations.Migration):
    dependencies=[('labs','0011_bookmarks')]
    operations=[migrations.RunPython(seed)]
