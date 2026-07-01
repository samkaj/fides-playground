{
  description = "Microsoft Agent Framework starter (uv + Python)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs = { self, nixpkgs }:
    let
      forAllSystems = nixpkgs.lib.genAttrs nixpkgs.lib.systems.flakeExposed;
    in {
      devShells = forAllSystems (system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          python = pkgs.python312;
        in {
          default = pkgs.mkShell {
            packages = [
              pkgs.uv
              python
            ];

            # Keep uv from downloading its own glibc-linked CPython on NixOS;
            # use the interpreter Nix provides instead.
            env = {
              UV_PYTHON_DOWNLOADS = "never";
              UV_PYTHON = python.interpreter;
            };

            shellHook = ''
              echo "fides-playground dev shell ready."
              echo "  uv sync          # install dependencies"
              echo "  uv run main.py   # run the starter"
            '';
          };
        });
    };
}
