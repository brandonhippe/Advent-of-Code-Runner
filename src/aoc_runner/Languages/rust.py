import sysconfig
import os
import platform
from pathlib import Path

from . import Language


class Rust(Language):
    """
    Class for Rust programs.
    """

    def __init__(self) -> None:
        super().__init__("rust")
        self.folder = True
        self.ext = ".rs"

    def executable_path(self, year: int, day: int) -> Path:
        return Path(
            "target",
            "release",
            f"rust_{year}_{day}{'.exe' if platform.system() == 'Windows' else ''}",
        )

    def parent_dir(self, year: int, day: int) -> Path:
        return Path(os.getcwd(), f"{year}", "rust", f"{day}")

    def compile_str(self, year: int, day: int) -> str:
        return "cargo build --release"

    def run_str(self, year: int, day: int) -> str:
        return f"cargo run --release {self.input_loc(year, day)}"

    def get_env(self) -> dict[str, str]:
        """
        Get the environment variables used when running Rust programs.
        """
        env = super().get_env()

        if platform.system() == "Linux":
            python_lib_dir = sysconfig.get_config_var("LIBDIR")

            if python_lib_dir:
                existing_ld_path = env.get("LD_LIBRARY_PATH", "")
                env["LD_LIBRARY_PATH"] = os.pathsep.join(
                    path for path in (python_lib_dir, existing_ld_path) if path
                )

        return env
