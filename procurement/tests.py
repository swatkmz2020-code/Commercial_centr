from decimal import Decimal
from django.test import SimpleTestCase
from django.core.exceptions import ValidationError
from .models import CommercialProposal


class ProposalCostTests(SimpleTestCase):
    def test_landed_cost(self):
        proposal = CommercialProposal(total_price=Decimal('1000'), discount_amount=Decimal('100'), transport_cost=Decimal('50'))
        self.assertEqual(proposal.material_cost, Decimal('900'))
        self.assertEqual(proposal.landed_cost, Decimal('950'))

    def test_excess_discount(self):
        proposal = CommercialProposal(total_price=Decimal('100'), discount_amount=Decimal('101'))
        with self.assertRaises(ValidationError):
            proposal.clean()
