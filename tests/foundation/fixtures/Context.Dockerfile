FROM scratch
COPY . /context/
CMD ["/context-probe-is-never-started"]
