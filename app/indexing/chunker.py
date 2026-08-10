"""Semantic chunker — block detection and size splitting."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


@dataclass
class Block:
    text: str
    block_type: str


class SemanticChunker:

    MIN_BLOCK_SIZE = 50

    def __init__(self, chunk_size: int = 500, overlap: int = 100) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.heading_patterns = [
            r"^\d+(\.\d+)*\s+[A-Z][A-Z\s\-/()]{2,}$",
            r"^(PART|SECTION|DIVISION)\s+\d+",
            r"^[A-Z][A-Z\s\-/()]{4,}$",
        ]
        self.bullet_patterns = [
            r"^[•●▪■◦]",
            r"^- ",
            r"^\* ",
            r"^\d+\.",
            r"^[a-zA-Z]\)",
        ]

    def is_heading(self, line: str) -> bool:
        line = line.strip()
        if not line:
            return False
        return any(re.match(p, line) for p in self.heading_patterns)

    def is_bullet(self, line: str) -> bool:
        line = line.strip()
        if not line:
            return False
        return any(re.match(p, line) for p in self.bullet_patterns)

    def is_table(self, line: str) -> bool:
        line = line.strip()
        if not line:
            return False
        if "|" in line or "\t" in line:
            return True
        return line.count("  ") >= 3

    def is_continuation_line(self, line: str) -> bool:
        line = line.strip()
        if not line or self.is_heading(line) or self.is_bullet(line) or self.is_table(line):
            return False
        if len(line) <= 35:
            return True
        return bool(re.fullmatch(r"[A-Za-z0-9().,/\\-]+", line))

    def split_into_blocks(self, text: str) -> List[str]:
        lines = text.splitlines()
        blocks: List[str] = []
        current_block: List[str] = []
        current_type: str | None = None
        pending_heading: str | None = None
        i = 0

        while i < len(lines):
            line = lines[i].strip()
            if current_block and current_type == "paragraph" and self.is_continuation_line(line):
                current_block[-1] += " " + line
                i += 1
                continue

            if not line:
                if current_block:
                    blocks.append("\n".join(current_block))
                    current_block = []
                    current_type = None
                i += 1
                continue

            if self.is_heading(line):
                if current_block:
                    blocks.append("\n".join(current_block))
                    current_block = []
                    current_type = None
                pending_heading = line
                i += 1
                continue

            block_type = (
                "bullet" if self.is_bullet(line)
                else "table" if self.is_table(line)
                else "paragraph"
            )

            if pending_heading is not None:
                current_block.append(pending_heading)
                pending_heading = None

            if current_type is None:
                current_block.append(line)
                current_type = block_type
            elif block_type == current_type:
                current_block.append(line)
            else:
                blocks.append("\n".join(current_block))
                current_block = [line]
                current_type = block_type
            i += 1

        if current_block:
            blocks.append("\n".join(current_block))
        return blocks

    def merge_blocks(self, blocks: List[str]) -> List[str]:
        if not blocks:
            return []
        merged: List[str] = []
        for block in blocks:
            block = block.strip()
            if not block:
                continue
            if not merged:
                merged.append(block)
                continue
            previous = merged[-1]
            if self.is_heading(previous):
                merged[-1] = previous + "\n" + block
                continue
            if len(block) <= 35:
                merged[-1] = previous + " " + block
                continue
            last_line = previous.split("\n")[-1].strip()
            if last_line and not re.search(r"[.!?:;]$", last_line):
                merged[-1] = previous + " " + block
                continue
            merged.append(block)
        return merged

    def split_sentences(self, text: str) -> List[str]:
        text = text.strip()
        if not text:
            return []
        sentences = re.split(r"(?<=[.!?])\s+", text)
        return [s.strip() for s in sentences if s.strip()]

    def is_bullet_block(self, block: str) -> bool:
        return self.is_bullet(block.split("\n")[0].strip())

    def is_table_block(self, block: str) -> bool:
        return self.is_table(block.split("\n")[0].strip())

    def _looks_like_table(self, block: str) -> bool:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            return False
        table_lines = sum(
            1 for ln in lines if ln.count("  ") >= 2 or "\t" in ln
        )
        return table_lines >= max(2, len(lines) // 2)

    def _split_table_block(self, block: str) -> List[str]:
        lines = block.splitlines()
        if len(block) <= self.chunk_size:
            return [block]

        header = lines[0] if lines else ""
        chunks: List[str] = []
        current: List[str] = []
        current_len = 0

        for line in lines:
            line_len = len(line) + 1
            if current and current_len + line_len > self.chunk_size:
                chunks.append("\n".join(current))
                current = [header] if header else []
                current_len = len(header) + 1 if header else 0
            current.append(line)
            current_len += line_len

        if current:
            chunks.append("\n".join(current))
        return chunks

    def split_large_block(self, block: str) -> List[str]:
        if self._looks_like_table(block):
            return self._split_table_block(block)
        if (self.is_bullet_block(block) or self.is_table_block(block)) and len(block) <= self.chunk_size:
            return [block]
        if len(block) <= self.chunk_size:
            return [block]

        chunks: List[str] = []
        current = ""
        for sentence in self.split_sentences(block):
            if len(sentence) > self.chunk_size:
                if current:
                    chunks.append(current.strip())
                    current = ""
                start = 0
                while start < len(sentence):
                    end = start + self.chunk_size
                    chunks.append(sentence[start:end].strip())
                    start += self.chunk_size - self.overlap
                continue
            if len(current) + len(sentence) + 1 <= self.chunk_size:
                current = f"{current} {sentence}".strip() if current else sentence
            else:
                chunks.append(current.strip())
                current = sentence
        if current:
            chunks.append(current.strip())
        return chunks

    def split_blocks(self, blocks: List[str]) -> List[str]:
        final: List[str] = []
        for block in blocks:
            final.extend(self.split_large_block(block))
        return final

    def chunk_text(
        self,
        pages: List[dict],
        document_type: str = "unknown",
        document_id: str = "unknown",
        parent_id: str = "unknown",
    ) -> List[dict]:
        chunks: List[dict] = []
        chunk_index = 0
        for page in pages:
            page_number = page["page_number"]
            text = page["text"].strip()
            if not text:
                continue
            blocks = self.split_blocks(self.merge_blocks(self.split_into_blocks(text)))
            for block in blocks:
                chunks.append(
                    {
                        "chunk_id": f"{document_id}_{parent_id}_p{page_number}_c{chunk_index}",
                        "document_id": document_id,
                        "parent_id": parent_id,
                        "document_type": document_type,
                        "page_number": page_number,
                        "chunk_index": chunk_index,
                        "text": block,
                    }
                )
                chunk_index += 1
        return chunks
