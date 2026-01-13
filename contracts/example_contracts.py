import smartpy as sp
from smartpy.templates import fa2_lib as fa2
from tzmerkle.smartpy.merkle_utils import verify_merkle_proof

# Main template for FA2 contracts
main = fa2.main


@sp.module
def my_module():
    import main
    import verify_merkle_proof

    class NFTContract(
        main.Admin,
        main.Fungible,
        main.OnchainviewBalanceOf,
    ):
        def __init__(self, admin_address, contract_metadata, ledger, token_metadata):
            main.OnchainviewBalanceOf.__init__(self)
            main.Fungible.__init__(self, contract_metadata, ledger, token_metadata)
            main.Admin.__init__(self, admin_address)
            self.data.merkle_root = sp.bytes("0x00")
            self.data.huge_image_index = 0

        @sp.entrypoint
        def seed_nft(self, metadata):
            assert sp.sender == self.data.administrator
            assert not self.data.token_metadata.contains(1), "TOKEN_MINTED"
            self.data.token_metadata[1] = sp.record(
                token_id=1,
                token_info=metadata
            )
        
        @sp.entrypoint
        def submit_chunk(self, params):
            sp.cast(params, sp.record(part_idx=sp.nat, part_data=sp.bytes, merkle_proof=sp.list[sp.bytes]))
            # verify merkle proof
            assert self.data.merkle_root == verify_merkle_proof.blake2b(sp.record(
                leaf=sp.pack((params.part_idx, params.part_data)),
                proof=params.merkle_proof
            )), "INVALID_PROOF"
            assert params.part_idx == self.data.huge_image_index, "INVALID_INDEX"
            if self.data.metadata.contains("huge_image"):
                self.data.metadata["huge_image"] += params.part_data
            else:
                self.data.metadata["huge_image"] = params.part_data
            self.data.huge_image_index += 1

            ledger_key = (sp.sender, 1)
            current_balance = self.data.ledger.get(ledger_key, default=0)
            self.data.ledger[ledger_key] = current_balance + 1
            self.data.supply[1] = self.data.supply.get(sp.nat(1), default=0) + 1


def compile_all(dir):
    @sp.add_test()
    def compile_nft():
        scenario = sp.test_scenario(f"{dir}/my_nft")
        admin = sp.test_account("Admin")
        nft = my_module.NFTContract(
            admin.address, sp.big_map(), {}, []
        )
        scenario += nft