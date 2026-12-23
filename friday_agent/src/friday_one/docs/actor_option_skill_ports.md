**A library skill with ports.** A skill whose card lists ports reads and predicts facts under the names of its ports, not
under yours. Take it as
`{"shared": "<skill>", "ports": {"<port>": "<fact>"}, "parameters": {"<parameter>": "<your value>"}}`. `ports` names for
every port the one fact of your `facts` it stands for: a fact with the form and the meaning the card gives, and no fact
for two ports. `parameters` may be left out; it names a parameter only where your scene needs another value than the
default on the card, of the same form. The skill sees your facts through its ports and no other fact of yours, and what
it predicts about a port is judged on the fact you named. `check` refuses a port without a fact, a fact your declaration
does not name, a fact your runs observed in another form, and a value of another form than the default.
