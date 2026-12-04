# Bundled third-party binary

`libgomp.so.1` is the GNU OpenMP runtime (GCC 8.5, AlmaLinux 8 build) taken unmodified from the
`scikit-learn` 1.9.1 manylinux wheel (`scikit_learn.libs/libgomp-*.so.1.0.0`), with one change: its
internal shared-object name was shortened in place from `libgomp-e985bcbb.so.1.0.0` to `libgomp.so.1`
so the dynamic linker accepts it for LightGBM.

It is loaded only when the host has no `libgomp.so.1` (see `_ensure_openmp` in
`app/services/model_service.py`). libgomp is part of the GCC Runtime Library and is distributed under
GPL-3.0 with the GCC Runtime Library Exception (https://www.gnu.org/licenses/gcc-exception-3.1.html).
Linux x86-64 only.
