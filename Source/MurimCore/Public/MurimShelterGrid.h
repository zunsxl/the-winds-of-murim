#pragma once

#include "Containers/Array.h"
#include "Containers/UnrealString.h"
#include "CoreTypes.h"
#include "MurimCoreTypes.h"

struct MURIMCORE_API FMurimCoverBox
{
	double MinXCm = 0.0;
	double MinYCm = 0.0;
	double FloorZCm = 0.0;
	double MaxXCm = 0.0;
	double MaxYCm = 0.0;
	double RoofZCm = 0.0;
};

/**
 * Pure deterministic 8 m uniform spatial shelter grid over the 512 x 576 m Shuangjin domain (§2.4).
 * 64 x 72 cells = 4608 cells, 4609 prefix offsets, <= 32 candidates/cell.
 * Missing or incomplete (< 4609 offsets) grids return exposed (false) before any array access.
 */
class MURIMCORE_API FMurimShelterGrid
{
public:
	static constexpr double DomainMinXCm = -26400.0;
	static constexpr double DomainMaxXCm = 24800.0;
	static constexpr double DomainMinYCm = -28800.0;
	static constexpr double DomainMaxYCm = 28800.0;
	static constexpr double CellSizeCm = 800.0;
	static constexpr int32 GridCols = 64;
	static constexpr int32 GridRows = 72;
	static constexpr int32 CellCount = GridCols * GridRows; // 4608
	static constexpr int32 PrefixOffsetCount = CellCount + 1; // 4609
	static constexpr int32 MaxBoxes = 4096;
	static constexpr int32 MaxCandidatesPerCell = 32;
	static constexpr double MaxRoofZCm = 6000.0;

	void Reset();
	bool Build(const TArray<FMurimCoverBox>& InBoxes, FString& OutError);

	bool IsValidCompleteGrid() const
	{
		return Cells.Num() == PrefixOffsetCount && !Boxes.IsEmpty();
	}

	bool IsPointSheltered(double XCm, double YCm, double ZCm) const;
	bool IsSegmentSheltered(const FMurimVec3& StartCm, const FMurimVec3& EndCm) const;

	const TArray<FMurimCoverBox>& GetBoxes() const { return Boxes; }
	const TArray<int32>& GetCells() const { return Cells; }
	const TArray<int32>& GetIndices() const { return Indices; }

	/** Raw-array query matching GPU Niagara HLSL guard semantics (returns false if Cells.Num() < 4609). */
	static bool QueryRawArrays(
		const TArray<FMurimCoverBox>& InBoxes,
		const TArray<int32>& InCells,
		const TArray<int32>& InIndices,
		double XCm,
		double YCm,
		double ZCm);

private:
	TArray<FMurimCoverBox> Boxes;
	TArray<int32> Cells;
	TArray<int32> Indices;
};
