#include "MurimShelterGrid.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCoreMath.h"

namespace
{
	int32 FloorDivCell(double CoordCm, double OriginCm, double CellCm)
	{
		const double Rel = (CoordCm - OriginCm) / CellCm;
		const int32 Trunc = static_cast<int32>(Rel);
		return (Rel < static_cast<double>(Trunc)) ? (Trunc - 1) : Trunc;
	}
	struct FCellSpan
	{
		int32 C0 = 0;
		int32 C1 = -1;
		int32 R0 = 0;
		int32 R1 = -1;
		bool bValid = false;
	};

	bool ValidateCoverBox(const FMurimCoverBox& B, int32 BoxIdx, FString& OutError)
	{
		const double Coords[6] = {B.MinXCm, B.MinYCm, B.FloorZCm, B.MaxXCm, B.MaxYCm, B.RoofZCm};
		for (double V : Coords)
		{
			if (!MurimCoreMath::IsFiniteDouble(V))
			{
				OutError = FString::Printf(TEXT("Cover box %d contains non-finite coordinate"), BoxIdx);
				return false;
			}
		}
		if (B.MinXCm > B.MaxXCm || B.MinYCm > B.MaxYCm || B.FloorZCm > B.RoofZCm)
		{
			OutError = FString::Printf(TEXT("Cover box %d has inverted min/max bounds"), BoxIdx);
			return false;
		}
		if (B.RoofZCm > FMurimShelterGrid::MaxRoofZCm)
		{
			OutError = FString::Printf(TEXT("Cover box %d roofZ %.2f exceeds %.2f"), BoxIdx, B.RoofZCm, FMurimShelterGrid::MaxRoofZCm);
			return false;
		}
		return true;
	}

	FCellSpan ComputeBoxCellSpan(const FMurimCoverBox& B)
	{
		FCellSpan Span;
		if (B.MaxXCm < FMurimShelterGrid::DomainMinXCm || B.MinXCm > FMurimShelterGrid::DomainMaxXCm
			|| B.MaxYCm < FMurimShelterGrid::DomainMinYCm || B.MinYCm > FMurimShelterGrid::DomainMaxYCm)
		{
			return Span;
		}
		Span.C0 = FMath::Clamp(FloorDivCell(B.MinXCm, FMurimShelterGrid::DomainMinXCm, FMurimShelterGrid::CellSizeCm), 0, FMurimShelterGrid::GridCols - 1);
		Span.C1 = FMath::Clamp(FloorDivCell(B.MaxXCm, FMurimShelterGrid::DomainMinXCm, FMurimShelterGrid::CellSizeCm), 0, FMurimShelterGrid::GridCols - 1);
		Span.R0 = FMath::Clamp(FloorDivCell(B.MinYCm, FMurimShelterGrid::DomainMinYCm, FMurimShelterGrid::CellSizeCm), 0, FMurimShelterGrid::GridRows - 1);
		Span.R1 = FMath::Clamp(FloorDivCell(B.MaxYCm, FMurimShelterGrid::DomainMinYCm, FMurimShelterGrid::CellSizeCm), 0, FMurimShelterGrid::GridRows - 1);
		Span.bValid = true;
		return Span;
	}

	bool AccumulateBoxCounts(const FCellSpan& Span, TArray<int32>& Counts, FString& OutError)
	{
		for (int32 R = Span.R0; R <= Span.R1; ++R)
		{
			for (int32 C = Span.C0; C <= Span.C1; ++C)
			{
				const int32 CellIdx = R * FMurimShelterGrid::GridCols + C;
				if (++Counts[CellIdx] > FMurimShelterGrid::MaxCandidatesPerCell)
				{
					OutError = FString::Printf(TEXT("Shelter cell (%d,%d) exceeds max %d candidates"), C, R, FMurimShelterGrid::MaxCandidatesPerCell);
					return false;
				}
			}
		}
		return true;
	}

	/** Inclusive bounds test. A NaN coordinate fails every comparison and stays exposed. */
	bool IsPointInCoverBox(const FMurimCoverBox& B, const FMurimVec3& P)
	{
		return P.X >= B.MinXCm && P.X <= B.MaxXCm
			&& P.Y >= B.MinYCm && P.Y <= B.MaxYCm
			&& P.Z >= B.FloorZCm && P.Z <= B.RoofZCm;
	}
}

void FMurimShelterGrid::Reset()
{
	Boxes.Reset();
	Cells.Reset();
	Indices.Reset();
}

bool FMurimShelterGrid::Build(const TArray<FMurimCoverBox>& InBoxes, FString& OutError)
{
	Reset();
	OutError.Reset();

	if (InBoxes.IsEmpty() || InBoxes.Num() > MaxBoxes)
	{
		OutError = FString::Printf(TEXT("Cover box count %d out of [1, %d]"), InBoxes.Num(), MaxBoxes);
		return false;
	}

	TArray<int32> Counts;
	Counts.SetNumZeroed(CellCount);
	TArray<FCellSpan> Spans;
	Spans.SetNum(InBoxes.Num());

	for (int32 BoxIdx = 0; BoxIdx < InBoxes.Num(); ++BoxIdx)
	{
		if (!ValidateCoverBox(InBoxes[BoxIdx], BoxIdx, OutError))
		{
			return false;
		}
		Spans[BoxIdx] = ComputeBoxCellSpan(InBoxes[BoxIdx]);
		if (Spans[BoxIdx].bValid && !AccumulateBoxCounts(Spans[BoxIdx], Counts, OutError))
		{
			return false;
		}
	}

	Cells.SetNumZeroed(PrefixOffsetCount);
	int32 Running = 0;
	for (int32 CellIdx = 0; CellIdx < CellCount; ++CellIdx)
	{
		Cells[CellIdx] = Running;
		Running += Counts[CellIdx];
	}
	Cells[CellCount] = Running;

	Indices.SetNumZeroed(Running);
	TArray<int32> WriteCursor = Cells;
	for (int32 BoxIdx = 0; BoxIdx < InBoxes.Num(); ++BoxIdx)
	{
		const FCellSpan& Span = Spans[BoxIdx];
		if (!Span.bValid)
		{
			continue;
		}
		for (int32 R = Span.R0; R <= Span.R1; ++R)
		{
			for (int32 C = Span.C0; C <= Span.C1; ++C)
			{
				Indices[WriteCursor[R * GridCols + C]++] = BoxIdx;
			}
		}
	}

	Boxes = InBoxes;
	return true;
}

bool FMurimShelterGrid::QueryRawArrays(
	const TArray<FMurimCoverBox>& InBoxes,
	const TArray<int32>& InCells,
	const TArray<int32>& InIndices,
	const FMurimVec3& PointCm)
{
	if (InCells.Num() < PrefixOffsetCount || InBoxes.IsEmpty())
	{
		return false;
	}
	if (PointCm.X < DomainMinXCm || PointCm.X > DomainMaxXCm || PointCm.Y < DomainMinYCm || PointCm.Y > DomainMaxYCm)
	{
		return false;
	}
	const int32 Col = FMath::Clamp(FloorDivCell(PointCm.X, DomainMinXCm, CellSizeCm), 0, GridCols - 1);
	const int32 Row = FMath::Clamp(FloorDivCell(PointCm.Y, DomainMinYCm, CellSizeCm), 0, GridRows - 1);
	const int32 CellIdx = Row * GridCols + Col;
	const int32 Begin = InCells[CellIdx];
	const int32 End = InCells[CellIdx + 1];
	if (Begin < 0 || End < Begin || End > InIndices.Num())
	{
		return false;
	}
	for (int32 Idx = Begin; Idx < End; ++Idx)
	{
		const int32 BoxIdx = InIndices[Idx];
		if (BoxIdx < 0 || BoxIdx >= InBoxes.Num())
		{
			continue;
		}
		if (IsPointInCoverBox(InBoxes[BoxIdx], PointCm))
		{
			return true;
		}
	}
	return false;
}

bool FMurimShelterGrid::IsPointSheltered(double XCm, double YCm, double ZCm) const
{
	return QueryRawArrays(Boxes, Cells, Indices, FMurimVec3{XCm, YCm, ZCm});
}

bool FMurimShelterGrid::IsSegmentSheltered(const FMurimVec3& StartCm, const FMurimVec3& EndCm) const
{
	if (!IsValidCompleteGrid())
	{
		return false;
	}
	// Sample endpoints and evenly spaced steps along the segment so fast rain crossing cell edges cannot tunnel.
	const double Dx = EndCm.X - StartCm.X;
	const double Dy = EndCm.Y - StartCm.Y;
	const double Dz = EndCm.Z - StartCm.Z;
	const double MaxComp = FMath::Max3(FMath::Abs(Dx), FMath::Abs(Dy), FMath::Abs(Dz));
	const int32 Steps = FMath::Clamp(static_cast<int32>(MaxComp / 200.0) + 1, 1, 16);
	for (int32 S = 0; S <= Steps; ++S)
	{
		const double T = static_cast<double>(S) / static_cast<double>(Steps);
		if (IsPointSheltered(StartCm.X + Dx * T, StartCm.Y + Dy * T, StartCm.Z + Dz * T))
		{
			return true;
		}
	}
	return false;
}
