import os
from pathlib import Path
import base64

from dotenv import load_dotenv
load_dotenv()

from pytezos import pytezos, ContractInterface

from tzmerkle import MerkleTree
from tzmerkle.hashes import blake2b


def png_to_data_uri(png_path: str) -> str:
    path = Path(png_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {png_path}")
    if path.suffix.lower() != ".png":
        raise ValueError("File must be a .png")

    with open(path, "rb") as f:
        png_bytes = f.read()

    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"data:image/png;base64,{b64}"


def load_contract(name):
    contract_path = os.path.join("build", name, "step_001_cont_0_contract.tz")
    return ContractInterface.from_file(contract_path)

def get_first_originated_contract(opg):
    return opg.opg_result['contents'][0]['metadata']['operation_result']['originated_contracts'][0]

if __name__ == "__main__":
    tiny_data_uri = png_to_data_uri("assets/tiny.png")
    big_data_uri = png_to_data_uri("assets/big.png")

    encoded = tiny_data_uri.encode()
    big_encoded = big_data_uri.encode()

    # split into 10kb chunks
    chunk_size = 10 * 1024
    chunks = [big_encoded[i:i + chunk_size] for i in range(0, len(big_encoded), chunk_size)]

    tree = MerkleTree("pair nat bytes", hash_fn=blake2b)
    for idx, chunk in enumerate(chunks):
        tree.add_leaf((idx, chunk))

    tree.build()
    
    print(tree.merkle_root)
    pt = pytezos.using(key=os.environ["TZ_SECRET_KEY"], shell="https://ghostnet.smartpy.io")

    nft = load_contract("my_nft")
    storage = {
        "administrator": pt.key.public_key_hash(),
        "metadata": {},
        "operators": {},
        "token_metadata": {},
        "supply": {},
        "ledger": {},
        "next_token_id": 0,
        "huge_image_index": 0,
        "merkle_root": tree.merkle_root,
    }
    opg = pt.origination(script=nft.script(initial_storage=storage)).send(min_confirmations=1)
    nft_contract = get_first_originated_contract(opg)
    print(f"NFT deployed at: {nft_contract}")

    nft = pt.contract(nft_contract)

    print(nft.seed_nft({
        "name": "Huge on-chain NFT".encode(),
        "description": "A huge version of this NFT is lazily stored on-chain through merkle proofs. For each shard submitted to the contract using a merkle-proof 1 edition is minted into the submitters wallet.".encode(),
        "artifact_uri": tiny_data_uri.encode(),
        "artifact_uri_big": "tezos-storage:huge_image".encode(),
    }).send(min_confirmations=1).hash())

    for idx, chunk in enumerate(chunks):
        proof = tree.get_proof((idx, chunk))
        opg = pt.contract(nft_contract).submit_chunk({
            "part_idx": idx,
            "part_data": chunk,
            "merkle_proof": proof
        }).send(min_confirmations=1)
        print(f"Submitted chunk {idx}, operation hash: {opg.hash()}")


