# Preserve the working base image; the overlay gets its own tag.
FROM friday-sim:ms3.0.1-cu121
ARG MANISKILL_COMMIT=17121e3f96e3ee3ed0c03610b17f8bc2864617af
ARG MSHAB_COMMIT=e9ff3d23496d38e4431c8d913e147ffa007f7f72
COPY docker/mshab/requirements.txt /opt/mshab-requirements.txt
COPY docker/mshab/constraints.txt /opt/mshab-constraints.txt
RUN pip uninstall -y mani_skill \
    && pip install --no-cache-dir -r /opt/mshab-requirements.txt -c /opt/mshab-constraints.txt \
    && git clone https://github.com/mani-skill/ManiSkill.git /opt/ManiSkill-HAB \
    && git -C /opt/ManiSkill-HAB checkout "$MANISKILL_COMMIT" \
    && git clone https://github.com/arth-shukla/mshab.git /opt/mshab \
    && git -C /opt/mshab checkout "$MSHAB_COMMIT" \
    && pip install --no-cache-dir --no-deps --no-build-isolation -e /opt/ManiSkill-HAB -e /opt/mshab \
    && pip check \
    && pip freeze --all > /opt/sim/mshab-installed-packages.txt \
    && printf '%s\n%s\n' "$MANISKILL_COMMIT" "$MSHAB_COMMIT" > /opt/sim/mshab-commits.txt
