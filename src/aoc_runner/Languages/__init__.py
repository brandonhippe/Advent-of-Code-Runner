"""
Language classes for Advent of Code.
"""

import datetime
import os
import platform
import re
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Set, Tuple
from zoneinfo import ZoneInfo

from .. import BASE_DIR
from ..subclass_container import SubclassContainer
from ..web import AOC_COOKIE, get_input

__all__ = ["Language", "LANGS", "get_released"]


def get_released(year: Optional[int] = None) -> List[int]:
    """
    Get a list of released years, if no year is given.
    If a year is given, get a list of released days for the given year.
    """
    now = datetime.datetime.now(tz=ZoneInfo("America/New_York"))
    if year:
        days = []
        for d in range(1, 26):
            if (
                datetime.datetime(
                    year, 12, d, 0, 0, 0, tzinfo=ZoneInfo("America/New_York")
                )
                > now
            ):
                return days

            days.append(d)

        return days

    years = []
    first_date = datetime.datetime(
        2015, 12, 1, 0, 0, 0, tzinfo=ZoneInfo("America/New_York")
    )
    while first_date < now:
        years.append(first_date.year)
        first_date = datetime.datetime(
            first_date.year + 1, 12, 1, 0, 0, 0, tzinfo=ZoneInfo("America/New_York")
        )

    return years


@dataclass
class Language(ABC):
    """
    Abstract class for a language used in Advent of Code.

    Methods for obtaining the parent directory, compile string, and run string are required.
    Methods for running the program and discovering all files are provided, but can be overridden.
    """

    lang: str
    changed: Set[Tuple[int, int]] = field(default_factory=set)
    ext: str = ""
    folder: bool = False
    ran: Set[Tuple[int, int]] = field(default_factory=set)

    def __post_init__(self):
        self.started = True

    def __str__(self) -> str:
        return self.lang

    def __len__(self) -> int:
        return len(self.ran)

    def __lt__(self, other: "Language | str") -> bool:
        if not isinstance(other, str):
            other = other.lang
        return self.lang < other

    def __hash__(self):
        return hash(self.lang)

    def run_func(
        self, year: int, day: int, verbose: bool = False
    ) -> Tuple[Tuple[Any, float], Tuple[Any, float]]:
        """
        Default runner function, uses the command line to run the program.
        """
        thisDir = os.getcwd()
        os.chdir(self.parent_dir(year, day))

        if compile_str := self.compile_str(year, day):
            git_status = subprocess.run(
                "git status --porcelain", shell=True, capture_output=True
            )

            executable_exists = self.executable_path(year, day).exists()

            if not executable_exists or re.search(
                rf"(M|A|D|R|C|U)\s+{year}.*[.\/]{day}[.\/].*\{self.ext}$",
                git_status.stdout.decode(),
                re.MULTILINE,
            ):
                output = subprocess.run(
                    compile_str, shell=True, capture_output=True, env=self.get_env()
                )

                if output.returncode:
                    raise ValueError(
                        f"Failed to compile {self.lang.title()} program: {year} day {day}: {output.stderr}"
                    )

        output = subprocess.run(
            self.run_str(year, day),
            shell=True,
            capture_output=True,
            text=True,
            env=self.get_env(),
        )
        os.chdir(thisDir)

        if output.returncode:
            raise ValueError(
                f"Failed to run {self.lang.title()} program: {year} day {day}: {output.stderr}"
            )

        if not output.stdout:
            raise ValueError(
                f"No output from {self.lang.title()} program: {year} day {day}"
            )

        output = output.stdout.splitlines()

        elapsed = []
        results = []
        current_part = None
        first_answer_line = True

        for line in output:
            stripped = line.strip()

            part_match = re.match(r"^Part\s+\d+:\s*(.*)$", stripped)
            if part_match:
                results.append("")
                current_part = len(results) - 1
                first_answer_line = True

                answer = part_match.group(1).strip()
                if answer:
                    results[current_part] = answer
                    first_answer_line = False

                continue

            if stripped.startswith("Ran in "):
                match = re.search(r"Ran in (\d+(?:\.\d+)?)", stripped)

                if match:
                    time = float(match.group(1))
                    unit = stripped[match.end() :].strip()

                    if unit == "ms":
                        time /= 1_000
                    elif unit in ["µs", "Âµs"]:
                        time /= 1_000_000
                    elif unit == "ns":
                        time /= 1_000_000_000
                    elif unit not in ["", "s", "seconds"]:
                        raise ValueError(f"Unknown time unit {unit}")

                    elapsed.append(time)

                current_part = None
                continue

            if current_part is not None:
                if first_answer_line:
                    # Preserve the original answer extraction behavior.
                    if ":" in line:
                        line = line.split(":", 1)[1].strip()

                    first_answer_line = False

                if results[current_part]:
                    results[current_part] += "\n"

                results[current_part] += line

        results = [answer if answer else None for answer in results]

        if verbose:
            try:
                term_width = os.get_terminal_size().columns
            except OSError:
                term_width = 80

            print(term_width * "-")
            print(f"{self.lang.title()} {year} day {day} output:")
            print("\n".join(output))

        return tuple(zip(results, elapsed))

    def discover(self, p: Path = os.getcwd()) -> List[Tuple[int, int]]:
        """
        Discover all files for the given language.
        """
        if self.folder:
            filename_regex = re.compile(rf"^(\d+)$")
        else:
            filename_regex = re.compile(rf"^(\d+){self.ext}$")

        scripts = []
        for year in get_released():
            par_dir = Path(p, str(year), self.lang)
            if not par_dir.exists():
                continue

            for f in os.listdir(par_dir):
                if fnum := filename_regex.match(f):
                    scripts.append((year, int(fnum.group(1))))

        return scripts

    def exists(self, year: int, day: int) -> bool:
        """
        Check if the file exists for the given year and day.
        """
        pardir = self.parent_dir(year, day)
        if not self.folder:
            pardir = Path(pardir, f"{day}{self.ext}")
        return self.parent_dir(year, day).exists()

    def input_loc(self, year: int, day: int) -> Path:
        """
        Get the input location for the given year and day.
        """
        if AOC_COOKIE:
            # return Path(Path(__file__).parent.parent, "Inputs", AOC_COOKIE, f"{year}_{day}.txt")
            return Path(BASE_DIR, "Inputs", AOC_COOKIE, f"{year}_{day}.txt")
        else:
            # return Path(Path(__file__).parent.parent.parent, "Inputs", f"{year}_{day}.txt")
            return Path(BASE_DIR, "Inputs", f"{year}_{day}.txt")

    def executable_path(self, year: int, day: int) -> Path:
        """
        Get the executable path for the given year and day.
        Is a relative path to the parent directory.
        """
        return Path(f"{day}{'.exe' if platform.system() == 'Windows' else ''}")

    def code_file(self, year: int, day: int) -> Path:
        """
        Get the path to the code file for the given year and day.
        """
        if self.folder:
            return Path(self.parent_dir(year, day), "src", f"main{self.ext}")
        return Path(self.parent_dir(year, day), f"{day}{self.ext}")

    def get_env(self) -> dict[str, str]:
        """
        Get the environment variables used when running the program.
        """
        return os.environ.copy()

    @abstractmethod
    def parent_dir(self, year: int, day: int) -> Path:
        """
        Get the parent directory for the given year and day.
        """
        pass

    @abstractmethod
    def compile_str(self, year: int, day: int) -> str:
        """
        Get the compile string for the given year and day.
        Return an empty string if no compilation is needed.
        """
        pass

    @abstractmethod
    def run_str(self, year: int, day: int) -> str:
        """
        Get the run string for the given year and day.
        """
        pass

    # DO NOT OVERRIDE THESE METHODS
    def run(
        self,
        year: int,
        day: int,
        verbose: bool = False,
        loggers: List[Any] = [],
        **kwargs,
    ) -> Tuple[Tuple[Any, float], Tuple[Any, float]]:
        """
        Run the program for the given year and day.
        Raises FileNotFoundError if the file does not exist.
        """
        if self.exists(year, day):
            # Get the input if it doesn't exist
            input_loc = self.input_loc(year, day)
            if not os.path.exists(input_loc):
                input_loc.parent.mkdir(parents=True, exist_ok=True)
                with open(input_loc, "w") as f:
                    f.write(get_input(year, day))

            results = []
            for part, (ans, time) in enumerate(self.run_func(year, day, verbose), 1):
                results.append((ans, time))
                self.add_part(
                    year, day, part, ans=ans, time=time, loggers=loggers, **kwargs
                )

            self.changed.add((year, day))

            return tuple(results)

        raise FileNotFoundError(f"No file found for {year} day {day}")

    def add_part(
        self,
        year: int,
        day: int,
        *args,
        ans: Optional[str] = None,
        time: Optional[float] = None,
        loggers: List[Any] = [],
        **kwargs,
    ) -> None:
        self.ran.add((year, day))
        self.log(
            year, day, *args, ans=ans, time=time, lang=self, loggers=loggers, **kwargs
        )

    def log(self, *args, loggers: List[Any] = [], **kwargs) -> None:
        for l in loggers:
            l.log(*args, **kwargs)


LANGS = SubclassContainer(Language, __all__, Path(__file__).parent, True)
